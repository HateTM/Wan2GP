"""Node settings assembly, variable substitution, config mapping and media port binding."""
from __future__ import annotations

import copy
import re
import string
from pathlib import Path
from typing import Any

from ..submission import normalize_submission_settings
from .ir import (
    ATTACHMENT_INPUT_KEYS,
    CONFIG_NODE_TYPES,
    GENERATION_NODE_TYPES,
    INPUT_NODE_TYPES,
    node_ports,
)

# UI-only keys that must never be sent to WanGP as generation settings.
SERVICE_PARAM_KEYS = {
    "poseCamera",
    "cache",
    "ui_state",
    "ui",
    "comfyui",
    "mode",
    "target_media",
    "output_name",
    "slot",
    "process_id",
}

NUMERIC_INT_KEYS = {
    "num_inference_steps",
    "video_length",
    "sliding_window_size",
    "sliding_window_overlap",
    "seed",
}
NUMERIC_NATIVE_SETTINGS = {
    "num_inference_steps", "steps", "video_length", "cfg_scale", "guidance_scale",
    "flow_shift", "shift", "shift_scale", "denoising_strength", "sliding_window_size",
    "sliding_window_overlap", "skip_steps_multiplier", "skip_steps_start_step_perc",
    "attention_sparsity", "image_refs_relative_size",
}
MODEL_DEFAULT_KEYS = {
    "num_inference_steps", "video_length", "cfg_scale", "guidance_scale", "guidance_phases",
    "flow_shift", "shift", "shift_scale", "sample_solver", "denoising_strength",
    "sliding_window_size", "sliding_window_overlap", "skip_steps_cache_type",
    "skip_steps_multiplier", "skip_steps_start_step_perc", "override_attention",
    "attention_sparsity", "image_refs_relative_size",
}

_BRACE_PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_./-]*)\s*\}\}")

_CONFIG_PORT_NAMES = {
    "resolution_config", "sampling_config", "attention_config", "lora_stack", "reference_composition",
}


def substitute_variables(value: Any, variables: dict[str, Any] | None) -> str:
    """Substitute ``{{name}}`` and ``$name`` / ``${name}`` variables.

    Unknown placeholders are left verbatim (documented, deterministic rule):
    ``string.Template.safe_substitute`` also keeps literal ``$5`` prices intact.
    """
    text = str(value or "")
    vars_dict = {str(k): v for k, v in (variables or {}).items()}

    def replace_braces(match: re.Match[str]) -> str:
        key = match.group(1)
        return str(vars_dict[key]) if key in vars_dict else match.group(0)

    text = _BRACE_PLACEHOLDER.sub(replace_braces, text)
    return string.Template(text).safe_substitute({k: str(v) for k, v in vars_dict.items()})


def sanitize_numeric_settings(settings: dict[str, Any]) -> dict[str, Any]:
    for key in NUMERIC_NATIVE_SETTINGS:
        if key not in settings:
            continue
        value = settings[key]
        if isinstance(value, bool) or isinstance(value, (dict, list, tuple)):
            settings.pop(key, None)
            continue
        if isinstance(value, str):
            value = value.strip()
            if not value:
                settings.pop(key, None)
                continue
            try:
                number = float(value)
            except ValueError:
                settings.pop(key, None)
                continue
            if key in NUMERIC_INT_KEYS:
                settings[key] = int(round(number))
            else:
                settings[key] = number
        elif isinstance(value, (int, float)) and key in NUMERIC_INT_KEYS:
            settings[key] = int(round(float(value)))
    # Seed may be integer -1 or non-numeric string; leave ints alone and sanitize dicts/bools.
    if "seed" in settings and (isinstance(settings["seed"], bool) or isinstance(settings["seed"], (dict, list))):
        settings.pop("seed", None)
    return settings


def config_settings_for_node(node: dict[str, Any]) -> dict[str, Any]:
    """Build the settings dict emitted by a CONFIG_NODE_TYPES node."""
    params = node.get("params") if isinstance(node.get("params"), dict) else {}
    ntype = node.get("type")
    if ntype == "resolution_config":
        out = {}
        for key in ("resolution", "resolution_tier", "aspect_ratio"):
            val = params.get(key)
            if val not in (None, "") and not (key == "resolution_tier" and str(val).lower() == "auto"):
                out[key] = copy.deepcopy(val)
        return out
    if ntype == "lora_stack":
        lora_names = params.get("activated_loras") or []
        if isinstance(lora_names, str):
            lora_names = [lora_names]
        return {
            "model_type": str(params.get("model_type") or ""),
            "base_model_type": str(params.get("base_model_type") or params.get("model_type") or ""),
            "activated_loras": [str(v).strip() for v in lora_names if str(v).strip()],
            "loras_multipliers": str(params.get("loras_multipliers") or ""),
        }
    if ntype == "sampling_config":
        keys = ("num_inference_steps", "steps", "sample_solver", "cfg_scale", "guidance_scale", "flow_shift", "shift", "denoising_strength")
        return {key: copy.deepcopy(params[key]) for key in keys if params.get(key) not in (None, "")}
    if ntype == "attention_config":
        keys = ("override_attention", "attention_sparsity", "skip_steps_cache_type", "skip_steps_multiplier", "skip_steps_start_step_perc")
        return {key: copy.deepcopy(params[key]) for key in keys if params.get(key) not in (None, "")}
    if ntype == "reference_composition":
        return {"image_refs_relative_size": copy.deepcopy(params["image_refs_relative_size"])} if params.get("image_refs_relative_size") not in (None, "") else {}
    return {}


def apply_connected_configuration(
    settings: dict[str, Any],
    params: dict[str, Any],
    inputs: dict[str, list[Any]],
    model_type: str,
    model_def: dict[str, Any] | None = None,
) -> None:
    """Connected config nodes override inline node params (mutates settings in place)."""
    def cfg(port_name: str) -> dict[str, Any]:
        vals = inputs.get(port_name) or []
        dicts = [v for v in vals if isinstance(v, dict)]
        return dicts[-1] if dicts else {}

    resolution = cfg("resolution_config")
    for key in ("resolution", "resolution_tier", "aspect_ratio"):
        if resolution.get(key) not in (None, ""):
            settings[key] = resolution[key]
    for port_name in ("sampling_config", "attention_config", "reference_composition"):
        for key, value in cfg(port_name).items():
            if value not in (None, "") and key != "base_model_type":
                settings[key] = value

    stack = cfg("lora_stack")
    if stack:
        stack_model = str(stack.get("base_model_type") or stack.get("model_type") or "")
        generation_base = str((model_def or {}).get("architecture") or (model_def or {}).get("base_model_type") or model_type)
        if stack_model and generation_base and stack_model not in {model_type, generation_base} and stack_model != str((model_def or {}).get("lora_family") or ""):
            raise ValueError(f"LoRA Stack family '{stack_model}' does not match generation model '{model_type}' ({generation_base}).")
        values = stack.get("activated_loras") or []
        if isinstance(values, str):
            values = [values]
        settings["activated_loras"] = [str(v).strip() for v in values if str(v).strip()]
        settings["loras_multipliers"] = str(stack.get("loras_multipliers") or "")


def _host_get(host: Any, name: str) -> Any:
    val = getattr(host, name, None)
    return val if callable(val) else None


def build_task_settings(
    node: dict[str, Any],
    inputs: dict[str, list[Any]],
    workflow_settings: dict[str, Any] | None,
    host: Any,
    *,
    model_def: dict[str, Any] | None = None,
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble WanGP ``submit_task`` settings for a generation node.

    ``host`` provides optional ``get_default_settings(model_type)`` and ``get_model_def(model_type)``.
    """
    params = node.get("params") if isinstance(node.get("params"), dict) else {}
    raw_node_settings = params.get("settings") if isinstance(params.get("settings"), dict) else {}
    model_type = str(params.get("model_type") or raw_node_settings.get("model_type") or "").strip()
    if not model_type:
        raise ValueError(f"{node.get('title') or node.get('id')} has no model selected (params.model_type).")

    model_def = model_def if model_def is not None else (
        (_host_get(host, "get_model_def") or (lambda _mt: None))(model_type)
    )

    defaults: dict[str, Any] = {}
    get_defaults = _host_get(host, "get_default_settings")
    if get_defaults:
        try:
            got = get_defaults(model_type)
            if isinstance(got, dict):
                defaults = copy.deepcopy(got)
        except Exception:
            defaults = {}

    settings: dict[str, Any] = dict(defaults)
    for key, value in raw_node_settings.items():
        if key not in SERVICE_PARAM_KEYS:
            settings[key] = copy.deepcopy(value)
    for key in MODEL_DEFAULT_KEYS:
        if key in defaults and key not in settings:
            settings[key] = copy.deepcopy(defaults[key])

    ports = node_ports(node, {model_type: model_def} if isinstance(model_def, dict) else {})
    port_input_keys = {name for name, p in ports.items() if p.get("direction") == "in"}
    media_attachment_keys = {p["attachment"] for p in ports.values() if p.get("attachment")}

    for key, value in params.items():
        if key in SERVICE_PARAM_KEYS or key == "settings":
            continue
        if key in _CONFIG_PORT_NAMES:
            continue
        if key in media_attachment_keys and key in inputs and inputs[key]:
            continue  # connected edge wins below
        settings[key] = copy.deepcopy(value)

    settings["model_type"] = model_type
    node_type = str(node.get("type") or "")
    if node_type in ("generate_image", "edit_image"):
        settings.setdefault("image_mode", 1)
        settings["image_mode"] = int(settings.get("image_mode") or 1)
    elif node_type == "inpaint_image":
        settings["image_mode"] = 2
    elif node_type in ("generate_video", "edit_video", "inpaint_video"):
        settings.setdefault("image_mode", 0)
        settings["image_mode"] = int(settings.get("image_mode") or 0)

    # Map connected media ports via explicit port "attachment" metadata.
    for port_name, port_def in ports.items():
        if port_def.get("direction") != "in":
            continue
        values = inputs.get(port_name) or []
        clean_values = [v for v in values if v not in (None, "")]
        attachment = port_def.get("attachment")
        if attachment and clean_values:
            if port_def.get("variadic"):
                flat: list[str] = []
                for item in clean_values:
                    if isinstance(item, list):
                        flat.extend(str(x) for x in item if str(x or "").strip())
                    else:
                        flat.append(str(item))
                settings[attachment] = flat
            else:
                last = clean_values[-1]
                settings[attachment] = str(last)

    prompt_values = [v for v in (inputs.get("prompt") or []) if v not in (None, "")]
    if prompt_values:
        settings["prompt"] = str(prompt_values[-1])
    elif "prompt" not in settings and isinstance(params.get("prompt"), str):
        settings["prompt"] = params["prompt"]

    # Numeric steps alias.
    if settings.get("steps") not in (None, "") and settings.get("num_inference_steps") in (None, ""):
        settings["num_inference_steps"] = settings["steps"]
    settings.pop("steps", None)

    # Inpainting flags follow WanGP core conventions (image_mode=2 + video_prompt_type inpaint flag).
    if node_type == "inpaint_image":
        settings["image_mode"] = 2
        settings["video_prompt_type"] = str((model_def or {}).get("inpaint_video_prompt_type") or settings.get("video_prompt_type") or "VAG")
    if node_type == "inpaint_video":
        settings["video_prompt_type"] = str((model_def or {}).get("inpaint_video_prompt_type") or settings.get("video_prompt_type") or "VAG")

    apply_connected_configuration(settings, params, inputs, model_type, model_def if isinstance(model_def, dict) else None)

    settings.setdefault("repeat_generation", 1)
    settings.setdefault("batch_size", 1)

    # Variable substitution on text/string settings (never alters non-strings).
    safe_vars = variables or {}
    for key, value in list(settings.items()):
        if isinstance(value, str) and key not in ("model_type",):
            settings[key] = substitute_variables(value, safe_vars)
    for item_key in ("image_refs", "activated_loras"):
        if isinstance(settings.get(item_key), list):
            settings[item_key] = [substitute_variables(v, safe_vars) for v in settings[item_key] if str(v or "").strip()]

    # Service keys can never leak into task_settings.
    for bad_key in SERVICE_PARAM_KEYS | {"settings"}:
        settings.pop(bad_key, None)

    sanitize_numeric_settings(settings)
    settings["model_type"] = model_type
    return normalize_submission_settings(settings)
