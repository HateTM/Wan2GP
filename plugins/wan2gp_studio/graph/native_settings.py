# Portions adapted from wan2gp-wanflow-ui (node_registry.py), licensed under Apache-2.0.
# Copyright 2026 WanFlow UI contributors. Licensed under the Apache License, Version 2.0.
# See THIRD_PARTY_NOTICES.md and LICENSE-APACHE-2.0.txt in the plugin root.
"""Build native_settings parameter descriptors directly from WanGP model definitions.

Lives in Studio so Generate's parameter schema never requires the optional
`wan2gp-wanflow-ui` plugin (nor its `/api/workflow/catalog` gate).
"""
from __future__ import annotations

import re
from typing import Any

from shared import extra_settings

CUSTOM_SETTINGS_MAX = 5

try:
    from shared.attention import get_override_attention_modes
except Exception:  # pragma: no cover - optional attention backend availability
    get_override_attention_modes = lambda: []  # type: ignore[assignment]


# Rendered by dedicated controls in the Generate view, omitted from native_settings.
CORE_CONTROL_KEYS = {"resolution", "video_length", "force_fps", "batch_size", "negative_prompt"}


def _choices(values: Any) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for value in values or []:
        if isinstance(value, dict):
            label = value.get("label", value.get("name", value.get("value", "")))
            item = value.get("value", value.get("id", label))
        elif isinstance(value, (list, tuple)) and len(value) >= 2:
            label, item = value[0], value[1]
        else:
            label = item = value
        if str(item or "").strip() or item == "":
            result.append({"label": str(label or item), "value": item})
    return result


def build_native_settings(model_def: dict[str, Any]) -> list[dict[str, Any]]:
    """Expose model settings with labels, ranges, types and enum choices from WanGP."""
    if not isinstance(model_def, dict):
        return []
    result: list[dict[str, Any]] = []
    try:
        definitions = extra_settings.iter_defs(model_def, only_visible=True, guidance_phases=1)
    except Exception:
        definitions = {}
    for key, definition in definitions.items():
        if key in CORE_CONTROL_KEYS:
            continue
        result.append({
            "key": key,
            "label": definition.label,
            "type": definition.type,
            "min": definition.min,
            "max": definition.max,
            "step": definition.step,
            "custom": bool(definition.custom),
            "disabled": key == "sliding_window_size" and bool(model_def.get("sliding_window_size_locked")),
            "default": (model_def.get("sliding_window_defaults") or {}).get("window_default") if key == "sliding_window_size" else None,
        })

    positions = {item["key"]: index for index, item in enumerate(result)}
    for custom_item in _custom_setting_descriptors(model_def):
        if custom_item["key"] in positions:
            result[positions[custom_item["key"]]] = custom_item
        else:
            positions[custom_item["key"]] = len(result)
            result.append(custom_item)

    enhancer_item = _prompt_enhancer_descriptor(model_def)
    if enhancer_item and enhancer_item["key"] not in positions:
        positions[enhancer_item["key"]] = len(result)
        result.append(enhancer_item)

    sample_solvers = _choices(model_def.get("sample_solvers"))
    if sample_solvers:
        result.append({"key": "sample_solver", "label": "Sampler / scheduler", "type": "string", "choices": sample_solvers})

    cache_choices = [{"label": "Auto / disabled", "value": ""}]
    for flag, value, label in (
        ("tea_cache", "tea", "Tea Cache"),
        ("mag_cache", "mag", "MAG Cache"),
        ("spectrum_cache", "spectrum", "Spectrum"),
        ("first_block_cache", "first_block", "First Block Cache"),
    ):
        if model_def.get(flag):
            cache_choices.append({"label": label, "value": value})
    if len(cache_choices) > 1:
        result.extend([
            {"key": "skip_steps_cache_type", "label": "Skip steps cache type", "type": "string", "choices": cache_choices},
            {"key": "skip_steps_multiplier", "label": str(model_def.get("skip_steps_multiplier_label") or "Cache threshold"), "type": "number", "choices": _choices(model_def.get("skip_steps_multiplier_choices"))},
            {"key": "skip_steps_start_step_perc", "label": "Skip steps starting moment (%)", "type": "integer", "min": 0, "max": 100, "step": 1},
        ])

    attention_modes: list[Any] = []
    try:
        attention_modes.extend(get_override_attention_modes() or [])
    except Exception:
        pass
    custom_modes = model_def.get("custom_attention_modes") or {}
    attention_modes.extend(
        key for key, value in custom_modes.items()
        if not isinstance(value, dict) or value.get("supported", True)
    )
    attention_choices = [{"label": "Auto / default", "value": ""}]
    seen = set()
    for mode in attention_modes:
        mode = str(mode or "").strip()
        if not mode or mode in seen:
            continue
        seen.add(mode)
        custom = custom_modes.get(mode) or {}
        attention_choices.append({"label": str(custom.get("label") or mode), "value": mode})
    if len(attention_choices) > 1:
        result.append({"key": "override_attention", "label": "Override Attention Mode", "type": "string", "choices": attention_choices})
        sparsity = model_def.get("attention_sparsity") or {}
        if "attention_sparsity" not in {item["key"] for item in result} and (
            sparsity or any(isinstance(custom_modes.get(mode), dict) and custom_modes[mode].get("supports_sparsity") for mode in seen)
        ):
            result.append({
                "key": "attention_sparsity",
                "label": str(sparsity.get("label") or "Attention sparsity"),
                "type": "number",
                "min": sparsity.get("start", 0.0),
                "max": sparsity.get("end", 4.0),
                "step": sparsity.get("inc", 0.05),
            })
    return result


def _custom_id(setting: dict[str, Any], index: int) -> str:
    for field in ("id", "name", "param"):
        raw = setting.get(field)
        if raw is not None and str(raw).strip():
            normalized = re.sub(r"[^a-z0-9_]+", "_", str(raw).strip().lower()).strip("_")
            if normalized:
                return normalized
    return f"custom_setting_{index + 1}"


def _number_or_none(value: Any) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _custom_setting_descriptors(model_def: dict[str, Any]) -> list[dict[str, Any]]:
    raw_list = model_def.get("custom_settings")
    if not isinstance(raw_list, list):
        return []
    items: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for index, setting in enumerate(raw_list[:CUSTOM_SETTINGS_MAX]):
        if not isinstance(setting, dict):
            continue
        setting_id = _custom_id(setting, index)
        if setting_id in used_ids:
            setting_id = f"custom_setting_{index + 1}"
        used_ids.add(setting_id)
        label = str(setting.get("label") or setting.get("name") or setting_id)
        description = str(setting.get("info") or setting.get("description") or "")
        raw_type = str(setting.get("type") or "text").strip().lower()
        entry: dict[str, Any] = {
            "key": setting_id,
            "label": label,
            "custom": True,
            "default": setting.get("default"),
            "description": description,
        }
        if raw_type == "int":
            entry.update({
                "type": "integer",
                "min": _number_or_none(setting.get("min")),
                "max": _number_or_none(setting.get("max")),
                "step": _number_or_none(setting.get("inc")) or 1,
            })
        elif raw_type == "float":
            entry.update({
                "type": "number",
                "min": _number_or_none(setting.get("min")),
                "max": _number_or_none(setting.get("max")),
                "step": _number_or_none(setting.get("inc")),
            })
        elif raw_type == "dropdown":
            choices = _choices(setting.get("choices"))
            if choices:
                entry.update({"type": "string", "choices": choices})
            else:
                entry.update({"type": "string"})
        else:
            entry.update({"type": "string"})
        if entry["key"] not in CORE_CONTROL_KEYS:
            items.append(entry)
    return items


def _prompt_enhancer_descriptor(model_def: dict[str, Any]) -> dict[str, Any] | None:
    enhancer_def = model_def.get("prompt_enhancer_def")
    default_value: Any = ""
    if isinstance(enhancer_def, dict) and isinstance(enhancer_def.get("labels"), dict):
        default_value = enhancer_def.get("default", "") or ""
        raw_image_mode = model_def.get("image_mode")
        image_mode = raw_image_mode if isinstance(raw_image_mode, int) and not isinstance(raw_image_mode, bool) else (
            0 if model_def.get("audio_only") else (1 if model_def.get("image_outputs") else 0)
        )
        mode_letter = "P" if image_mode > 0 else "V"
        choices: list[dict[str, Any]] = [{"label": "Disabled", "value": ""}]
        seen_values: set[str] = {""}
        for key, label in enhancer_def["labels"].items():
            text_key = str(key)
            modes = "".join(ch for ch in text_key if ch in "VP")
            if not modes or mode_letter in modes:
                value = text_key.replace("V", "").replace("P", "")
                if value not in seen_values:
                    seen_values.add(value)
                    choices.append({"label": str(label), "value": value})
    else:
        fallback_labels = {
            "T": "Text prompt",
            "TI": "Text + image",
            "V": "Video prompt",
            "T1": "Edit instruction",
            "TI1": "Compose from text",
        }
        selection = model_def.get("prompt_enhancer_choices_allowed")
        if not isinstance(selection, list) or not selection:
            selection = ["T"] if model_def.get("audio_only") else ["T", "TI"]
        choices = [{"label": "Disabled", "value": ""}]
        for value in selection:
            text_value = str(value or "")
            choices.append({"label": fallback_labels.get(text_value, f"Mode {text_value}"), "value": text_value})

    if len(choices) <= 1:
        return None
    return {
        "key": "prompt_enhancer",
        "label": "Prompt enhancer",
        "type": "string",
        "choices": choices,
        "default": default_value,
        "description": "Rewrite the prompt before denoising. Disabled keeps your prompt verbatim.",
    }


def build_resolution_choices(getter: Any, current_resolution: Any, model_def: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize host get_resolution_choices output into [{label, value}] descriptors."""
    if not callable(getter):
        return []
    try:
        resolved = getter(current_resolution, model_def)
        choices = resolved[0] if isinstance(resolved, (list, tuple)) else resolved
    except Exception:
        return []
    return _choices(choices)
