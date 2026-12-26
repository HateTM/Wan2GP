# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Model-aware port derivation and port compatibility rules for Studio IR nodes."""
from __future__ import annotations

from typing import Any

from .schema import (
    CONFIG_INPUT_KINDS,
    CONFIG_NODE_TYPES,
    GENERATION_NODE_TYPES,
    INPUT_NODE_TYPES,
    MEDIA_COMPATIBLE,
    MEDIA_PORT_TYPES,
    TEXT_PORT_TYPES,
    _canonical_type,
)


def _choice_strings(raw: Any) -> list[str]:
    if isinstance(raw, dict):
        raw = raw.get("choices") if "choices" in raw else raw.get("selection")
    if isinstance(raw, (list, tuple)):
        return [str(v or "") for v in raw if v is not None]
    return []


def _image_inputs_caps(model_def: dict[str, Any] | None) -> dict[str, bool]:
    if not isinstance(model_def, dict):
        return {"start": True, "end": True, "reference": True, "control": False, "inpaint": False}
    meta = model_def.get("metadata") if isinstance(model_def.get("metadata"), dict) else {}
    mi = meta.get("media_inputs") if isinstance(meta.get("media_inputs"), dict) else {}
    img = mi.get("image") if isinstance(mi.get("image"), dict) else None
    if img is not None and {"start", "end", "reference", "control"} <= set(img.keys()):
        return {
            "start": bool(img.get("start")),
            "end": bool(img.get("end")),
            "reference": bool(img.get("reference")),
            "control": bool(img.get("control")),
            "inpaint": bool(img.get("mask")) or bool(model_def.get("inpaint_support")),
        }
    allowed = str(model_def.get("image_prompt_types_allowed") or "")
    image_outputs = bool(model_def.get("image_outputs", False))
    ref_values = _choice_strings(model_def.get("image_ref_choices")) + _choice_strings(model_def.get("guide_custom_choices"))
    reference_choices = [v for v in ref_values if "F" not in v]
    has_reference = any("I" in v for v in reference_choices)
    guide_values = (
        _choice_strings(model_def.get("guide_preprocessing"))
        + _choice_strings(model_def.get("guide_custom_choices"))
        + _choice_strings(model_def.get("custom_video_selection"))
    )
    has_control = any("V" in v for v in guide_values)
    image_control = image_outputs and not bool(model_def.get("reference_video_enabled", False))
    mask_values = _choice_strings(model_def.get("mask_preprocessing"))
    img_map = img or {}
    return {
        "start": bool(img_map["start"]) if "start" in img_map else ("S" in allowed),
        "end": bool(img_map["end"]) if "end" in img_map else ("E" in allowed or bool(model_def.get("end_frames_always_enabled"))),
        "reference": bool(img_map["reference"]) if "reference" in img_map else has_reference,
        "control": bool(img_map["control"]) if "control" in img_map else ((image_control and has_control) or (image_outputs and bool(model_def.get("inpaint_support")))),
        "inpaint": bool(img_map["mask"]) if "mask" in img_map else (image_outputs and (any("A" in v for v in mask_values) or bool(model_def.get("inpaint_support")))),
    }


def _video_inputs_caps(model_def: dict[str, Any] | None) -> dict[str, bool]:
    if not isinstance(model_def, dict):
        return {"guide": True, "continue": True}
    meta = model_def.get("metadata") if isinstance(model_def.get("metadata"), dict) else {}
    mi = meta.get("media_inputs") if isinstance(meta.get("media_inputs"), dict) else {}
    vid = mi.get("video") if isinstance(mi.get("video"), dict) else None
    if vid is not None and {"control", "continue"} <= set(vid.keys()):
        return {
            "guide": bool(vid.get("control")) or bool(vid.get("reference")) or bool(model_def.get("video_edit")) or bool(model_def.get("inpaint_support")),
            "continue": bool(vid.get("continue")),
        }
    allowed = str(model_def.get("image_prompt_types_allowed") or "")
    image_outputs = bool(model_def.get("image_outputs", False))
    guide_values = (
        _choice_strings(model_def.get("guide_preprocessing"))
        + _choice_strings(model_def.get("guide_custom_choices"))
        + _choice_strings(model_def.get("custom_video_selection"))
    )
    has_guide = (not image_outputs) and (
        any("V" in v for v in guide_values)
        or "V" in allowed
        or "L" in allowed
        or bool(model_def.get("reference_video_enabled"))
        or bool(model_def.get("video_edit"))
        or bool(model_def.get("inpaint_support"))
    )
    vid_map = vid or {}
    return {
        "guide": bool(vid_map["control"]) if "control" in vid_map else has_guide,
        "continue": bool(vid_map["continue"]) if "continue" in vid_map else ("V" in allowed),
    }


def _audio_inputs_caps(model_def: dict[str, Any] | None) -> dict[str, bool]:
    if not isinstance(model_def, dict):
        return {"prompt": False, "reference": False}
    meta = model_def.get("metadata") if isinstance(model_def.get("metadata"), dict) else {}
    mi = meta.get("media_inputs") if isinstance(meta.get("media_inputs"), dict) else {}
    aud = mi.get("audio") if isinstance(mi.get("audio"), dict) else None
    if aud is not None and ("prompt" in aud or "reference" in aud):
        return {
            "prompt": bool(aud.get("prompt")),
            "reference": bool(aud.get("reference")),
        }
    return {
        "prompt": bool(model_def.get("any_audio_prompt")) or bool(model_def.get("audio_prompt_choices")),
        "reference": bool(model_def.get("reference_audio_enabled")),
    }


def _out(out_type: str, **extra: Any) -> dict[str, Any]:
    return {"direction": "out", "type": out_type, **extra}


def _in(
    in_type: str,
    *,
    optional: bool = True,
    variadic: bool = False,
    attachment: str | None = None,
    config_kind: str | None = None,
) -> dict[str, Any]:
    d: dict[str, Any] = {"direction": "in", "type": in_type, "optional": optional}
    if variadic:
        d["variadic"] = True
    if attachment:
        d["attachment"] = attachment
    if config_kind:
        d["config_kind"] = config_kind
    return d


def node_ports(node: dict[str, Any], model_defs: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """Server-side port table so frontend and engine never disagree on inputs."""
    node_type = _canonical_type(node.get("type"))
    params = node.get("params") if isinstance(node.get("params"), dict) else {}
    model_type = str(params.get("model_type") or "").strip()
    model_def = (model_defs or {}).get(model_type) if model_type and model_defs else None
    if model_def is None and isinstance(params.get("model"), dict):
        model_def = params["model"]

    if node_type == "subgraph":
        sub = params.get("subgraph") if isinstance(params.get("subgraph"), dict) else {}
        interface = sub.get("interface") if isinstance(sub.get("interface"), dict) else {}
        ports: dict[str, dict[str, Any]] = {}
        for entry in interface.get("inputs") or []:
            if isinstance(entry, dict) and str(entry.get("name") or "").strip():
                p = _in(
                    str(entry.get("type") or "media"),
                    optional=bool(entry.get("optional", True)),
                    variadic=bool(entry.get("variadic", False)),
                    config_kind=str(entry["config_kind"]) if entry.get("config_kind") else None,
                )
                ports[str(entry["name"]).strip()] = p
        for entry in interface.get("outputs") or []:
            if isinstance(entry, dict) and str(entry.get("name") or "").strip():
                out: dict[str, Any] = _out(str(entry.get("type") or "media"))
                if entry.get("config_kind"):
                    out["config_kind"] = str(entry["config_kind"])
                ports[str(entry["name"]).strip()] = out
        return ports

    if node_type in GENERATION_NODE_TYPES:
        output_type = "audio" if node_type == "generate_audio" else ("image" if node_type.endswith("_image") else "video")
        ports: dict[str, dict[str, Any]] = {"prompt": _in("prompt", optional=True)}
        icaps = _image_inputs_caps(model_def)
        vcaps = _video_inputs_caps(model_def)
        acaps = _audio_inputs_caps(model_def)

        if node_type in ("edit_image", "inpaint_image"):
            ports["image_start"] = _in("image", optional=False, attachment="image_start")
            if node_type == "edit_image" and (model_def is None or icaps["control"]):
                ports["image_guide"] = _in("image", optional=True, attachment="image_guide")
        elif node_type != "generate_audio":
            if model_def is None or icaps["start"]:
                ports["image_start"] = _in("image", optional=True, attachment="image_start")
            if model_def is not None and icaps["control"]:
                ports["image_guide"] = _in("image", optional=True, attachment="image_guide")

        if icaps["end"] and node_type not in ("inpaint_image", "generate_audio"):
            ports["image_end"] = _in("image", optional=True, attachment="image_end")
        if (model_def is None or icaps["reference"]) and node_type not in ("inpaint_video", "generate_audio"):
            ports["image_refs"] = _in("image", optional=True, variadic=True, attachment="image_refs")

        if node_type in ("edit_video", "inpaint_video") or (node_type == "generate_video" and (model_def is None or vcaps["guide"])):
            ports["video_guide"] = _in("video", optional=True, attachment="video_guide")
        if node_type == "inpaint_image":
            ports["image_mask"] = _in("mask", optional=True, attachment="image_mask")
        if node_type == "inpaint_video":
            ports["video_mask"] = _in("mask", optional=True, attachment="video_mask")
        if node_type == "generate_audio" or (model_def is not None and (acaps["prompt"] or acaps["reference"])):
            ports["audio_guide"] = _in("audio", optional=True, attachment="audio_guide")

        for port_name, kind in CONFIG_INPUT_KINDS.items():
            if port_name in ("resolution_config", "reference_composition") and node_type == "generate_audio":
                continue
            ports[port_name] = _in("config", optional=True, config_kind=kind)
        ports["output"] = _out(output_type)
        return ports

    if node_type in CONFIG_NODE_TYPES:
        out_port = "stack" if node_type == "lora_stack" else "settings"
        kind = CONFIG_INPUT_KINDS[node_type]
        return {out_port: _out("config", config_kind=kind)}
    if node_type == "text":
        return {"text": _out("text")}
    if node_type == "prompt_enhancer":
        return {
            "prompt": _in("prompt", optional=True),
            "images": _in("image", optional=True, variadic=True),
            "text": _out("text"),
        }
    if node_type in INPUT_NODE_TYPES:
        return {
            "input_image": {"image": _out("image")},
            "input_video": {"video": _out("video")},
            "input_audio": {"audio": _out("audio")},
            "input_mask_image": {"mask": _out("mask")},
            "input_mask_video": {"mask": _out("mask")},
            "load_media": {"media": _out("media")},
        }[node_type]
    if node_type in ("last_frame", "extract_frame"):
        return {"video": _in("video", optional=False), "image": _out("image")}
    if node_type == "image_sequence":
        return {"images": _in("image", optional=False, variadic=True), "video": _out("video")}
    if node_type == "video_probe":
        return {"video": _in("video", optional=False), "text": _out("text"), "metadata": _out("text")}
    if node_type == "postprocess":
        return {
            "media": _in("media", optional=True),
            "references": _in("image", optional=True, variadic=True),
            "audio": _in("audio", optional=True),
            "output": _out("media"),
        }
    if node_type == "ffmpeg_concat":
        return {"videos": _in("video", optional=False, variadic=True), "output": _out("video")}
    if node_type == "ffmpeg_mux_audio":
        return {"video": _in("video", optional=False), "audio": _in("audio", optional=False), "output": _out("video")}
    if node_type in ("ffmpeg_trim", "ffmpeg_resize", "ffmpeg_fps", "ffmpeg_remove_audio"):
        return {"video": _in("video", optional=False), "output": _out("video")}
    return {}


def ports_compatible(source_port: dict[str, Any], target_port: dict[str, Any]) -> bool:
    if not source_port or not target_port:
        return False
    src_type = str(source_port.get("type") or "")
    dst_type = str(target_port.get("type") or "")
    if source_port.get("direction") != "out" or target_port.get("direction") != "in":
        return False
    if src_type == "config" or dst_type == "config":
        if src_type != "config" or dst_type != "config":
            return False
        sk, dk = source_port.get("config_kind"), target_port.get("config_kind")
        return sk is None or dk is None or sk == dk
    if src_type in TEXT_PORT_TYPES and dst_type in TEXT_PORT_TYPES:
        return True
    if src_type in MEDIA_PORT_TYPES and dst_type in MEDIA_PORT_TYPES:
        return dst_type in MEDIA_COMPATIBLE.get(src_type, {src_type})
    return False
