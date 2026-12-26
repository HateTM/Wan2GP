"""Pure parameter/port/unsupported-node extraction helpers for ComfyUI adapters."""
from __future__ import annotations

import copy
from typing import Any

from ..ir import ports_compatible
from .registry import infer_wan2gp_model_type, map_sampler_name


def unique_node_id(candidate: str, used: set[str]) -> str:
    base = candidate if candidate.startswith("c") else f"c{candidate}"
    if base not in used:
        used.add(base)
        return base
    idx = 2
    while f"{base}_{idx}" in used:
        idx += 1
    final = f"{base}_{idx}"
    used.add(final)
    return final


def pick_port_by_slot(
    ports: dict[str, dict[str, Any]],
    slot: int,
    direction: str,
    preferred_name: str | None = None,
) -> str:
    names = [name for name, p in ports.items() if p.get("direction") == direction]
    if preferred_name and preferred_name in names:
        return preferred_name
    if 0 <= slot < len(names):
        return names[slot]
    return names[0] if names else ""


def resolve_mapped_port_name(
    raw_name: str,
    ports: dict[str, dict[str, Any]],
    direction: str,
    slot: int,
    aliases: dict[str, str] | None = None,
    source_port: dict[str, Any] | None = None,
) -> str:
    names = [name for name, p in ports.items() if p.get("direction") == direction]
    if not names:
        return ""

    def _compatible(candidate: str) -> bool:
        if not candidate or candidate not in ports:
            return False
        if source_port is None:
            return True
        return ports_compatible(source_port, ports[candidate])

    if raw_name:
        if _compatible(raw_name):
            return raw_name
        if aliases and raw_name in aliases and _compatible(aliases[raw_name]):
            return aliases[raw_name]
        low = raw_name.lower()
        for name in names:
            if name.lower() == low and _compatible(name):
                return name

    if source_port is not None and direction == "in":
        src_type = str(source_port.get("type") or "")
        preferred_order: tuple[str, ...] = ()
        if src_type == "video":
            preferred_order = ("video_guide", "video", "media")
        elif src_type == "audio":
            preferred_order = ("audio_guide", "audio", "media")
        elif src_type == "mask":
            preferred_order = ("image_mask", "video_mask", "mask")
        elif src_type == "image":
            preferred_order = ("image_start", "image_refs", "image_guide", "image_end", "images", "media")
        elif src_type in ("text", "prompt"):
            preferred_order = ("prompt", "text")
        for cand in preferred_order:
            if _compatible(cand):
                return cand

    if 0 <= slot < len(names) and _compatible(names[slot]):
        return names[slot]
    return ""


def extract_lora_entries(widgets: dict[str, Any], raw_inputs: dict[str, Any]) -> tuple[list[str], str]:
    loras: list[str] = []
    mults: list[str] = []
    for val in list(raw_inputs.values()) + list(widgets.values()):
        if isinstance(val, dict) and ("lora" in val or "name" in val):
            if val.get("on", True) is False:
                continue
            name = str(val.get("lora") or val.get("name") or "").strip()
            if name:
                loras.append(name)
                strength = val.get("strength", val.get("strength_model", 1.0))
                mults.append(str(strength if strength is not None else 1.0))
    if not loras:
        name = str(raw_inputs.get("lora_name") or widgets.get("lora_name") or "").strip()
        if name:
            loras.append(name)
            strength = raw_inputs.get("strength_model", widgets.get("strength_model", raw_inputs.get("strength", widgets.get("strength", 1.0))))
            mults.append(str(strength if strength is not None else 1.0))
    return loras, " ".join(mults)


def extract_prompt_text(widgets: dict[str, Any], raw_inputs: dict[str, Any]) -> str:
    for src in (raw_inputs, widgets):
        for key in ("text", "prompt", "positive_prompt", "string", "value"):
            val = src.get(key)
            if isinstance(val, str) and val.strip():
                return val
    for val in widgets.values():
        if isinstance(val, str) and val.strip():
            return val
    return ""


def extract_model_hint(
    widgets: dict[str, Any],
    raw_inputs: dict[str, Any],
    props: dict[str, Any] | None = None,
) -> str:
    for src in (raw_inputs, widgets):
        for key in ("ckpt_name", "unet_name", "model_name", "model", "diffusion_model"):
            val = src.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    if isinstance(props, dict):
        models_meta = props.get("models")
        if isinstance(models_meta, list):
            for item in models_meta:
                if isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip():
                    return item["name"].strip()
    for val in widgets.values():
        if isinstance(val, str) and any(val.lower().endswith(ext) for ext in (".safetensors", ".ckpt", ".pt", ".pth", ".gguf", ".bin")):
            return val.strip()
    return ""


def extract_media_filename(widgets: dict[str, Any], raw_inputs: dict[str, Any]) -> str:
    for src in (raw_inputs, widgets):
        for key in ("path", "image", "video", "audio", "file", "filename"):
            val = src.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    for val in widgets.values():
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def extract_resolution(widgets: dict[str, Any], raw_inputs: dict[str, Any]) -> str:
    w = raw_inputs.get("width", widgets.get("width"))
    h = raw_inputs.get("height", widgets.get("height"))
    try:
        wi = int(float(w))
        hi = int(float(h))
        if wi > 0 and hi > 0:
            return f"{wi}x{hi}"
    except (TypeError, ValueError):
        pass
    return ""


def build_unsupported_entry(
    *,
    node_id: str,
    source_id: str,
    class_type: str,
    title: str,
    position: dict[str, float],
    enabled: bool,
    reason: str,
    fmt: str,
    spec: dict[str, Any],
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": node_id,
        "source_id": source_id,
        "class_type": class_type or "unknown",
        "title": title or class_type or source_id,
        "position": {"x": float(position.get("x", 0.0)), "y": float(position.get("y", 0.0))},
        "enabled": bool(enabled),
        "reason": reason,
        "format": fmt,
    }
    if fmt == "comfyui-ui":
        entry["inputs"] = copy.deepcopy(spec.get("inputs") or [])
        entry["outputs"] = copy.deepcopy(spec.get("outputs") or [])
        entry["widgets_values"] = copy.deepcopy(spec.get("widgets_values") or [])
        entry["properties"] = copy.deepcopy(spec.get("properties") if isinstance(spec.get("properties"), dict) else {})
        if isinstance(spec.get("size"), (list, tuple)):
            entry["size"] = list(spec["size"])
    else:
        entry["raw_inputs"] = copy.deepcopy(spec.get("inputs") if isinstance(spec.get("inputs"), dict) else {})
        entry["properties"] = copy.deepcopy(spec.get("properties") if isinstance(spec.get("properties"), dict) else {})
    return entry


def build_sampler_params(
    widgets: dict[str, Any],
    raw_inputs: dict[str, Any],
    *,
    model_hint: str,
    sink_info: dict[str, Any],
    latent_info: dict[str, Any],
    target_kind: str,
    model_defs: dict[str, dict[str, Any]] | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Extract WanGP generation settings from ComfyUI sampler inputs/widgets; return (params, comfy_extra)."""
    params: dict[str, Any] = {}
    extra: dict[str, Any] = {}
    merged = {**widgets, **raw_inputs}

    model_type = infer_wan2gp_model_type(model_hint, target_kind, model_defs)
    if model_type:
        params["model_type"] = model_type

    steps = merged.get("steps", merged.get("num_inference_steps"))
    if steps is not None:
        try:
            params["num_inference_steps"] = int(float(steps))
        except (TypeError, ValueError):
            extra["steps"] = steps

    cfg = merged.get("cfg", merged.get("guidance_scale", merged.get("cfg_scale")))
    if cfg is not None:
        try:
            params["guidance_scale"] = float(cfg)
        except (TypeError, ValueError):
            extra["cfg"] = cfg

    seed = merged.get("seed", merged.get("noise_seed"))
    if seed is not None:
        try:
            params["seed"] = int(float(seed))
        except (TypeError, ValueError):
            extra["seed"] = seed

    denoise = merged.get("denoise", merged.get("denoising_strength"))
    if denoise is not None:
        try:
            params["denoising_strength"] = float(denoise)
        except (TypeError, ValueError):
            extra["denoise"] = denoise

    solver = map_sampler_name(merged.get("sampler_name", merged.get("sample_solver")))
    if solver:
        params["sample_solver"] = solver

    prompt_val = merged.get("prompt")
    if isinstance(prompt_val, str) and prompt_val.strip():
        params["prompt"] = prompt_val

    if isinstance(sink_info.get("fps"), (int, float)) and sink_info["fps"] > 0:
        params["force_fps"] = str(int(sink_info["fps"])) if float(sink_info["fps"]).is_integer() else str(sink_info["fps"])
    if isinstance(latent_info.get("video_length"), int) and latent_info["video_length"] > 0:
        params["video_length"] = latent_info["video_length"]

    consumed = {
        "steps", "num_inference_steps", "cfg", "guidance_scale", "cfg_scale",
        "seed", "noise_seed", "denoise", "denoising_strength", "sampler_name",
        "sample_solver", "prompt", "control_after_generate", "model", "positive",
        "negative", "latent_image", "samples", "text_embeds", "image_embeds",
        "start_image", "image", "vae",
    }
    for k, v in widgets.items():
        if k not in consumed and not isinstance(v, list):
            extra[k] = copy.deepcopy(v)
    return params, extra
