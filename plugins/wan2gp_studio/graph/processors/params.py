# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Resolve ``postprocess`` node params against a processor catalog.

Canonical node params::

    {"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": {"multiplier": 2}}

``method`` is the catalog process id and the scale travels in ``parameters.multiplier``. Graphs saved
by earlier releases and ComfyUI imports carry WanGP's serialized value in ``method`` instead
(``seedvr2*4``, or the formerly concatenated ``lanczos2`` / ``rife4``) and a few top-level keys
(``prompt``, ``replace_voice_sample``). They resolve to the same canonical form and stay untouched on disk.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from . import host
from .catalog import MULTIPLIER, PROCESS_TYPE_IDS, ProcessorCatalog

#: ``params`` keys that hold the processor; ``method`` first, the other two as saved by earlier graphs.
METHOD_KEYS = ("method", "temporal_upsampling", "spatial_upsampling")
#: Top-level keys naming the file to process when the node's ``media`` input is not connected.
SOURCE_KEYS = ("media_source", "video_source", "audio_source")
#: Top-level keys of graphs saved before processor parameters moved into ``params.parameters``.
LEGACY_PARAMETER_KEYS = {"prompt": "prompt", "replace_voice_sample": "voice_sample", "replace_voice_sample2": "voice_sample2"}
#: Methods the executor fell back to before processors were discovered; kept where no catalog can help.
FALLBACK_METHODS = {"spatial_upsampling": "lanczos2", "temporal_upsampling": "rife4", "soundtrack": "mmaudio"}
_PREVIEW_LIMIT = 12
_CONCATENATED_SCALE = re.compile(r"(.*?)(\d+(?:\.\d+)?)")
_SPACED_SEPARATOR = re.compile(r"\s*\*\s*")


@dataclass
class ResolvedPostprocess:
    process_type: str
    process_id: str
    parameters: dict[str, Any]
    value: str
    process: dict[str, Any] | None = None
    #: True when the catalog does not know the processor and the params pass through as written.
    legacy: bool = False


def format_multiplier(scale: float) -> str:
    return str(int(scale)) if float(scale).is_integer() else f"{scale:g}"


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
        return number if math.isfinite(number) else None
    return None


def _same(item: Any, value: Any) -> bool:
    if isinstance(item, bool) or isinstance(value, bool):
        return item is value
    if isinstance(item, (int, float)) and isinstance(value, (int, float)):
        return float(item) == float(value)
    return item == value


def _article(kind: str) -> str:
    return "an" if kind[:1] in "aeiou" else "a"


def _descriptor(process: dict[str, Any], name: str) -> dict[str, Any] | None:
    return next((p for p in process.get("parameters") or [] if isinstance(p, dict) and p.get("name") == name), None)


def _label(descriptor: dict[str, Any]) -> str:
    return str(descriptor.get("label") or descriptor.get("name") or "value")


def _preview(values: Any) -> str:
    items = [format_multiplier(v) if isinstance(v, float) else str(v) for v in values]
    return ", ".join(items[:_PREVIEW_LIMIT]) + (", …" if len(items) > _PREVIEW_LIMIT else "")


def split_method_value(value: Any, known_ids: Any) -> tuple[str, float | None]:
    """Split a serialized processor value into ``(process id, scale)`` against the known ids.

    ``seedvr2*4`` is WanGP's current encoding, ``rife4`` and ``lanczos1.5`` the former concatenated one.
    A value that is itself a known id (``seedvr2``, ``dlss5``) is never split.
    """
    text = str(value or "").strip()
    if not text:
        return "", None
    known = {str(item).lower(): str(item) for item in known_ids}
    key = _SPACED_SEPARATOR.sub("*", text.lower())
    if key in known:
        return known[key], None
    head, separator, tail = key.rpartition("*")
    scale = _as_number(tail) if separator else None
    if scale is not None and head in known:
        return known[head], scale
    match = _CONCATENATED_SCALE.fullmatch(key)
    if match and match.group(1) in known:
        scale = _as_number(match.group(2))
        if scale is not None:
            return known[match.group(1)], scale
    return text, None


def coerce_parameter(value: Any, descriptor: dict[str, Any]) -> tuple[Any, str]:
    """Validate one parameter value against its descriptor; returns ``(value, "")`` or ``(None, problem)``."""
    kind = str(descriptor.get("type") or "string")
    label = _label(descriptor)
    try:
        if kind == "number":
            if isinstance(value, bool):
                raise ValueError
            value = float(value)
            if not math.isfinite(value):
                raise ValueError
        elif kind == "integer":
            number = float(value)
            if isinstance(value, bool) or not math.isfinite(number) or number != int(number):
                raise ValueError
            value = int(number)
        elif kind == "boolean":
            if isinstance(value, str) and value.strip().lower() in ("true", "false"):
                value = value.strip().lower() == "true"
            if not isinstance(value, bool):
                raise ValueError
        elif kind == "string":
            if not isinstance(value, str):
                raise ValueError
            value = value.strip()
        elif kind == "array":
            if not isinstance(value, (list, tuple)):
                raise ValueError
            value = list(value)
        elif kind == "object":
            if not isinstance(value, dict):
                raise ValueError
        else:
            return value, ""  # a type WanGP owns: passed through as written
    except (TypeError, ValueError, OverflowError):
        return None, f"{label} must be {_article(kind)} {kind}."
    allowed = descriptor.get("enum")
    if isinstance(allowed, (list, tuple)) and allowed:
        match = next((item for item in allowed if _same(item, value)), None)
        if match is None:
            return None, f"{label} must be one of: {_preview(allowed)}."
        value = match
    minimum, maximum = _as_number(descriptor.get("minimum")), _as_number(descriptor.get("maximum"))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if minimum is not None and value < minimum:
            return None, f"{label} must be at least {format_multiplier(minimum)}."
        if maximum is not None and value > maximum:
            return None, f"{label} must be at most {format_multiplier(maximum)}."
    return value, ""


def normalize_parameters(
    process: dict[str, Any],
    values: dict[str, Any],
    *,
    provided: frozenset[str] = frozenset(),
) -> tuple[dict[str, Any], list[str]]:
    """Reconcile a node's parameter values with what the processor declares.

    ``provided`` names parameters that a connected input supplies. A processor that declares no
    parameters gets its values passed through untouched.
    """
    descriptors = {str(p["name"]): p for p in process.get("parameters") or [] if isinstance(p, dict) and p.get("name")}
    if not descriptors:
        return dict(values), []
    problems = [f"unsupported parameter '{name}'" for name in sorted(set(values) - set(descriptors))]
    out: dict[str, Any] = {}
    for name, descriptor in descriptors.items():
        value = values.get(name)
        if value is None or value == "" or value == []:
            if name in provided:
                continue
            default = descriptor.get("default")
            if default is None and descriptor.get("required", True):
                problems.append(f"{_label(descriptor)} is required")
                continue
            if default is None:
                continue
            value = default
        value, problem = coerce_parameter(value, descriptor)
        if problem:
            problems.append(problem)
        else:
            out[name] = value
    return out, problems


def _multiplier_choices(process: dict[str, Any]) -> list[float]:
    enum = (_descriptor(process, MULTIPLIER) or {}).get("enum") or []
    return [number for number in (_as_number(item) for item in enum) if number is not None]


def _multiplier(process: dict[str, Any], values: dict[str, Any], encoded_scale: float | None) -> tuple[float | None, str]:
    """The node's scale, else the one encoded in a legacy value, else the processor's default."""
    choices = _multiplier_choices(process)
    label = _label(_descriptor(process, MULTIPLIER) or {"name": MULTIPLIER})
    raw = values.get(MULTIPLIER)
    if raw is None or raw == "":
        scale = encoded_scale
        if scale is None or (choices and scale not in choices):
            default = _as_number(process.get("default_multiplier"))
            scale = default if choices and default in choices else (choices[0] if choices else default)
        return scale, ""
    scale = _as_number(raw)
    if scale is None:
        return None, f"{label} must be a number."
    if choices and scale not in choices:
        return None, f"{label} must be one of: {_preview(choices)}."
    return scale, ""


def build_process_value(process: dict[str, Any], multiplier: Any) -> str:
    """Serialized WanGP value of a spatial or temporal process: ``seedvr2*4``, or the bare id when it has no scale."""
    process_id = str(process.get("id") or "")
    if host.host_loaded():
        try:
            value = host.postprocessing_catalog().build_process_value(process, {MULTIPLIER: multiplier})
            if value:
                return str(value)
        except Exception:  # noqa: BLE001 - fall back to the documented encoding
            pass
    scale = _as_number(multiplier)
    return f"{process_id}*{format_multiplier(scale)}" if scale is not None and _descriptor(process, MULTIPLIER) else process_id


def resolve_postprocess(
    params: dict[str, Any] | None,
    catalog: ProcessorCatalog | None,
    *,
    audio_connected: bool = False,
) -> tuple[ResolvedPostprocess, list[str]]:
    """Resolve a ``postprocess`` node's params; problems are user-facing validation errors."""
    params = params if isinstance(params, dict) else {}
    problems: list[str] = []
    process_type = str(params.get("process_type") or "").strip()
    if process_type not in PROCESS_TYPE_IDS:
        supported = ", ".join(PROCESS_TYPE_IDS)
        return ResolvedPostprocess(process_type, "", {}, ""), [f"unsupported process_type '{process_type}' (choose from: {supported})"]

    method = next((str(params[key]).strip() for key in METHOD_KEYS if str(params.get(key) or "").strip()), "")
    raw_values = params.get("parameters")
    if raw_values is None:
        raw_values = {}
    if not isinstance(raw_values, dict):
        problems.append("parameters must be an object.")
        raw_values = {}
    values = dict(raw_values)
    for legacy_key, name in LEGACY_PARAMETER_KEYS.items():
        if params.get(legacy_key) not in (None, "") and values.get(name) in (None, ""):
            values[name] = params[legacy_key]

    known = catalog.for_type(process_type) if catalog is not None else []
    if not known:
        # No processor of this kind is registered (headless): keep the params as written.
        process_id = method or FALLBACK_METHODS.get(process_type, "")
        return ResolvedPostprocess(process_type, process_id, values, process_id, legacy=True), problems

    process_id, encoded_scale = split_method_value(method, [p["id"] for p in known])
    if not method:
        problems.append(f"no processor selected (params.method); choose one of: {_preview([p['id'] for p in known])}")
    elif process_id not in {p["id"] for p in known}:
        problems.append(f"unknown {process_type} processor '{method}'; available: {_preview([p['id'] for p in known])}")
    process = catalog.find(process_type, process_id) if catalog is not None else None
    if process is None:
        return ResolvedPostprocess(process_type, process_id, values, method, legacy=True), problems
    if process.get("status") == "disabled":
        reason = str(process.get("reason_disabled") or "").strip()
        problems.append(f"processor '{process_id}' is disabled" + (f": {reason}" if reason else ""))

    scale, problem = _multiplier(process, values, encoded_scale)
    if problem:
        problems.append(problem)
        values.pop(MULTIPLIER, None)  # reported once: the processor's default is used to carry on
        scale = _multiplier(process, {}, None)[0]
    if _descriptor(process, MULTIPLIER) is not None and scale is not None:
        values[MULTIPLIER] = scale
    parameters, parameter_problems = normalize_parameters(
        process, values, provided=frozenset({"audio_source"} if audio_connected else ()),
    )
    problems.extend(parameter_problems)
    value = build_process_value(process, parameters.get(MULTIPLIER))
    return ResolvedPostprocess(process_type, process_id, parameters, value, process), problems


def postprocess_problems(
    catalog: ProcessorCatalog,
    node: dict[str, Any],
    *,
    media_kind: str | None = None,
    audio_connected: bool = False,
) -> list[str]:
    """Validation errors of one ``postprocess`` node; ``media_kind`` is the type of its connected ``media`` input."""
    params = node.get("params") if isinstance(node.get("params"), dict) else {}
    resolved, problems = resolve_postprocess(params, catalog, audio_connected=audio_connected)
    process = resolved.process
    if not problems and media_kind and process is not None and media_kind not in (process.get("media") or []):
        problems = [f"'{process.get('label') or resolved.process_id}' does not process {media_kind}s"]
    return [f"Postprocess node {node.get('id')}: {problem}" for problem in problems]
