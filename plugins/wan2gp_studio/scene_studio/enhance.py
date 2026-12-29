# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Prompt Enhancer integration for H3 Scene Studio."""
from __future__ import annotations

import copy
import threading
from collections.abc import Mapping
from typing import Any

_ENHANCE_LOCK = threading.Lock()
_DISABLED_DETAIL = "Prompt Enhancer выключен в настройках WanGP. Включите его в Configuration и повторите."
_UNAVAILABLE_DETAIL = "Prompt Enhancer недоступен в этой версии WanGP."
_BUSY_DETAIL = "Улучшение промпта уже выполняется. Дождитесь завершения."


class EnhanceError(RuntimeError):
    """User-facing Prompt Enhancer error with an HTTP status."""

    def __init__(self, detail: str, status_code: int = 409) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _plugin_attr(plugin: Any, name: str) -> Any:
    value = getattr(plugin, name, None)
    return value if callable(value) else None


def _server_config(plugin: Any) -> dict[str, Any]:
    config = getattr(plugin, "server_config", None)
    return config if isinstance(config, dict) else {}


def _is_enabled(plugin: Any) -> bool:
    value = _server_config(plugin).get("enhancer_enabled", 0)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "on", "yes"}
    return bool(value)


def _has_enhancer(plugin: Any) -> bool:
    return _plugin_attr(plugin, "enhance_prompt") is not None and _plugin_attr(plugin, "get_prompt_enhancer_choices") is not None


def enhance_status(rt: Any) -> dict[str, Any]:
    plugin = rt.plugin
    if not _has_enhancer(plugin):
        return {"enabled": False, "reason": _UNAVAILABLE_DETAIL}
    if not _is_enabled(plugin):
        return {"enabled": False, "reason": _DISABLED_DETAIL}
    return {"enabled": True, "reason": None}


def _get_model_def(plugin: Any, session: Any, model_type: str) -> dict[str, Any] | None:
    for owner in (plugin, session):
        fn = getattr(owner, "get_model_def", None)
        if not callable(fn):
            continue
        try:
            result = fn(model_type)
        except Exception:
            result = None
        if isinstance(result, dict):
            return result
    return None


def _extract_modes(choices: Any) -> list[str]:
    modes: list[str] = []
    if isinstance(choices, (list, tuple)):
        for item in choices:
            if isinstance(item, str):
                mode = item
            elif isinstance(item, (list, tuple)) and item:
                mode = str(item[-1] if len(item) > 1 else item[0])
            else:
                continue
            if mode and "A" not in mode:
                modes.append(mode)
    return modes


def _select_text_mode(model_def: dict[str, Any], choices_fn: Any, inputs: dict[str, Any]) -> str:
    modes: list[str] = []
    try:
        raw = choices_fn(
            model_def,
            audio_only=bool(model_def.get("audio_only", False)),
            image_mode=int(inputs.get("image_mode") or 0),
            include_disabled=False,
            video_prompt_type=str(inputs.get("video_prompt_type") or ""),
            inputs=inputs,
        )
        choices = raw[0] if isinstance(raw, tuple) and raw else raw
        modes = _extract_modes(choices)
    except Exception:
        modes = []
    if not modes:
        enhancer_def = model_def.get("prompt_enhancer_def") or {}
        selection = enhancer_def.get("selection") if isinstance(enhancer_def, dict) else None
        modes = [str(mode) for mode in selection or [] if mode and "A" not in str(mode)]
    if "T" in modes:
        return "T"
    text_modes = [mode for mode in modes if mode.startswith("T")]
    if text_modes:
        return text_modes[0]
    raise EnhanceError("Для выбранной модели нет текстового режима Prompt Enhancer. Выберите H3 Ref2VA.", 409)


def _inputs_for(session: Any, model_type: str, prompt: str) -> dict[str, Any]:
    inputs: dict[str, Any] = {}
    merge = getattr(session, "merge_settings_with_defaults", None)
    if callable(merge):
        try:
            merged = merge({"model_type": model_type, "prompt": prompt, "prompt_enhancer": "T"})
            if isinstance(merged, dict):
                inputs.update(merged)
        except Exception:
            pass
    if not inputs:
        get_defaults = getattr(session, "get_default_settings", None)
        if callable(get_defaults):
            try:
                defaults = get_defaults(model_type)
                if isinstance(defaults, dict):
                    inputs.update(defaults)
            except Exception:
                pass
    inputs["model_type"] = model_type
    inputs["prompt"] = prompt
    inputs["prompt_enhancer"] = "T"
    # Text-only storyboard refinement: do not pull Scene Studio media into WanGP inputs.
    inputs["image_prompt_type"] = ""
    inputs["video_prompt_type"] = ""
    inputs["audio_prompt_type"] = ""
    inputs["image_start"] = None
    inputs["image_end"] = None
    inputs["image_refs"] = None
    inputs["video_guide"] = None
    inputs["video_source"] = None
    inputs["audio_guide"] = None
    inputs.setdefault("alt_prompt", "")
    inputs.setdefault("image_mode", 0)
    inputs.setdefault("video_length", 81)
    inputs.setdefault("force_fps", "")
    return inputs


def _extract_prompt(result: Any) -> str:
    if isinstance(result, (list, tuple)):
        value = result[0] if result else ""
    else:
        value = result
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    try:
        from shared.utils import prompt_parser

        prefix = prompt_parser.PROMPT_UNIT_PREFIX
        if prefix:
            text = "\n".join(line for line in text.splitlines() if not line.startswith(prefix))
    except Exception:
        pass
    return text.strip()


def _build_state(session: Any, model_type: str, inputs: dict[str, Any]) -> dict[str, Any]:
    raw_state = getattr(session, "_state", None)
    try:
        base_state = copy.deepcopy(raw_state) if isinstance(raw_state, Mapping) else {}
    except Exception:
        base_state = {}
    state = dict(base_state)
    state.update({
        "active_form": "add",
        "model_type": model_type,
        "all_settings": {model_type: inputs},
    })
    return state


def enhance_prompt(rt: Any, payload: dict[str, Any]) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise EnhanceError("Тело запроса должно быть JSON-объектом.", 400)
    raw_prompt = payload.get("prompt")
    prompt = raw_prompt.strip() if isinstance(raw_prompt, str) else ""
    if not prompt:
        raise EnhanceError("Введите промпт для улучшения.", 400)
    model_type = payload.get("model_type")
    model_type = model_type.strip() if isinstance(model_type, str) else ""
    if not model_type:
        raise EnhanceError("Не выбрана модель H3 для Prompt Enhancer.", 400)
    raw_context = payload.get("context")
    if raw_context is not None and not isinstance(raw_context, str):
        raise EnhanceError("Поле context должно быть строкой.", 400)
    context = raw_context.strip()[:4000] if isinstance(raw_context, str) else ""
    if context:
        source_prompt = f"{prompt}\n\nControl guidance: {context}"
    else:
        source_prompt = prompt

    plugin = rt.plugin
    wrapper_fn = _plugin_attr(plugin, "enhance_prompt")
    choices_fn = _plugin_attr(plugin, "get_prompt_enhancer_choices")
    if wrapper_fn is None or choices_fn is None:
        raise EnhanceError(_UNAVAILABLE_DETAIL, 503)
    if not _is_enabled(plugin):
        raise EnhanceError(_DISABLED_DETAIL, 409)

    if not _ENHANCE_LOCK.acquire(blocking=False):
        raise EnhanceError(_BUSY_DETAIL, 409)
    try:
        session = rt.session_or_503()
        model_def = _get_model_def(plugin, session, model_type)
        if model_def is None:
            raise EnhanceError(f"Модель «{model_type}» не найдена.", 400)
        inputs = _inputs_for(session, model_type, source_prompt)
        mode = _select_text_mode(model_def, choices_fn, inputs)
        state = _build_state(session, model_type, inputs)
        try:
            from shared.gradio.progress import WangpProgress

            progress = WangpProgress()
        except Exception as exc:
            raise EnhanceError("Не удалось инициализировать прогресс Prompt Enhancer.", 500) from exc
        try:
            result = wrapper_fn(
                state,
                source_prompt,
                str(inputs.get("alt_prompt") or ""),
                mode,
                inputs.get("multi_images_gen_type", 1),
                inputs.get("multi_prompts_gen_type", "FG"),
                inputs.get("overrides", ""),
                str(inputs.get("video_prompt_type") or ""),
                str(inputs.get("image_prompt_type") or ""),
                str(inputs.get("audio_prompt_type") or ""),
                progress=progress,
            )
        except EnhanceError:
            raise
        except Exception as exc:
            raise EnhanceError(f"Prompt Enhancer завершился с ошибкой: {exc}", 500) from exc
        enhanced = _extract_prompt(result)
        if not enhanced:
            raise EnhanceError("Prompt Enhancer не вернул улучшенный промпт. Попробуйте ещё раз.", 409)
        if enhanced == source_prompt:
            raise EnhanceError("Prompt Enhancer не изменил промпт. Попробуйте изменить исходный текст.", 409)
        return {"prompt": enhanced}
    finally:
        _ENHANCE_LOCK.release()
