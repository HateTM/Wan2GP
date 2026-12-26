# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Snapshot of WanGP's registered post-processors for the graph engine and the SPA.

The data is WanGP's own: ``postprocessing.catalog`` is the discovery behind Deepy's ``wangp_postprocess``.
This module adapts it to graph nodes (audio file inputs, weight status), caches it briefly and offers a
provider seam so tests and headless harnesses can inject a catalog.
"""
from __future__ import annotations

import inspect
import json
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

from . import host
from .preprocessors import collect_preprocessors

logger = logging.getLogger(__name__)

#: The stages WanGP dispatches post-processors by, in menu order (``postprocessing.catalog.PROCESS_TYPE_*``).
PROCESS_TYPES: tuple[dict[str, Any], ...] = (
    {"id": "spatial_upsampling", "label": "Spatial Upsampling", "media": ["image", "video"]},
    {"id": "temporal_upsampling", "label": "Temporal Upsampling", "media": ["video"]},
    {"id": "soundtrack", "label": "Soundtrack", "media": ["video"]},
    {"id": "voice_replacement", "label": "Voice Replacement", "media": ["video"]},
    {"id": "audio_edit", "label": "Audio Edit", "media": ["audio"]},
)
PROCESS_TYPE_IDS = tuple(entry["id"] for entry in PROCESS_TYPES)
AUDIO_PROCESS_TYPES = frozenset({"soundtrack", "voice_replacement", "audio_edit"})
#: Media kinds a graph ``postprocess`` node can receive; WanGP's 3D refiners and texturers stay out.
GRAPH_MEDIA = ("video", "image", "audio")
MULTIPLIER = "multiplier"
CACHE_TTL_SECONDS = 10.0

#: Parameter names of Deepy's media ids, renamed to the audio file inputs of a graph node.
AUDIO_MEDIA_PARAMETERS = {
    "audio_media_id": {
        "name": "audio_source", "label": "Audio source", "media_type": "audio",
        "description": "Audio file to use as the soundtrack. Connect the node's audio input or set a file path.",
    },
    "voice_sample_media_id": {
        "name": "voice_sample", "label": "Voice sample", "media_type": "audio",
        "description": "Audio file with the voice to transfer.",
    },
    "voice_sample2_media_id": {
        "name": "voice_sample2", "label": "Second voice sample", "media_type": "audio",
        "description": "Audio file with the second voice to transfer.",
    },
}


@dataclass(frozen=True)
class ProcessorCatalog:
    processes: tuple[dict[str, Any], ...] = ()
    preprocessors: tuple[dict[str, Any], ...] = ()
    #: "live" (read from the running WanGP), "none" (headless) or "error" (discovery failed).
    source: str = "none"
    errors: tuple[str, ...] = ()
    generated_at: float = 0.0

    def find(self, process_type: str, process_id: str) -> dict[str, Any] | None:
        return next((p for p in self.processes if p["type"] == process_type and p["id"] == process_id), None)

    def for_type(self, process_type: str) -> list[dict[str, Any]]:
        return [p for p in self.processes if p["type"] == process_type]

    def postprocess_problems(self, node: dict[str, Any], *, media_kind: str | None = None, audio_connected: bool = False) -> list[str]:
        """Validation errors of one ``postprocess`` node against this catalog."""
        from .params import postprocess_problems  # noqa: PLC0415 - params reads this module's constants

        return postprocess_problems(self, node, media_kind=media_kind, audio_connected=audio_connected)

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "generated_at": self.generated_at,
            "errors": list(self.errors),
            "process_types": [dict(entry) for entry in PROCESS_TYPES],
            "processes": list(self.processes),
            "preprocessors": list(self.preprocessors),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any] | None) -> "ProcessorCatalog":
        """Wrap an injected catalog (test fixture, headless harness), filling in every optional field."""
        payload = payload if isinstance(payload, dict) else {}
        default_media = {entry["id"]: list(entry["media"]) for entry in PROCESS_TYPES}
        processes = []
        for raw in payload.get("processes") or []:
            if not isinstance(raw, dict) or raw.get("type") not in PROCESS_TYPE_IDS or not str(raw.get("id") or ""):
                continue
            process = dict(raw)
            process["id"] = str(process["id"])
            process.setdefault("label", process["id"])
            process.setdefault("description", "")
            process["media"] = [str(m) for m in process.get("media") or default_media[process["type"]]]
            process.setdefault("status", "unknown")
            process["parameters"] = [dict(p) for p in process.get("parameters") or [] if isinstance(p, dict)]
            weights = dict(process.get("weights") or {})
            process["weights"] = {"status": weights.get("status") or "unknown", "missing": list(weights.get("missing") or [])}
            processes.append(process)
        preprocessors = [dict(p) for p in payload.get("preprocessors") or [] if isinstance(p, dict)]
        return cls(
            processes=tuple(processes),
            preprocessors=tuple(preprocessors),
            source=str(payload.get("source") or "none"),
            errors=tuple(str(error) for error in payload.get("errors") or []),
            generated_at=float(payload.get("generated_at") or 0.0),
        )


def _jsonable(value: Any) -> Any:
    """Deep copy that also turns tuples and foreign numeric types into plain JSON data."""
    return json.loads(json.dumps(value, default=str))


def _handler_download_defs(handler: Any) -> list[Any]:
    """Download definitions of the variants a handler currently offers (nothing is downloaded)."""
    query = getattr(handler, "query_download_defs", None) or getattr(handler, "query_download_def", None)
    if not callable(query):
        return []
    kwargs = {"enabled_only": True} if "enabled_only" in inspect.signature(query).parameters else {}
    result = query(**kwargs)
    return list(result) if isinstance(result, list) else ([result] if result is not None else [])


def _weights_status(core: Any, process_type: str, process_id: str) -> dict[str, Any]:
    try:
        if process_type == "spatial_upsampling":
            registry = core.spatial_upsamplers
            default = registry.default_multiplier_for_method(process_id)
            value = core.build_process_value({"id": process_id, "type": process_type}, {MULTIPLIER: default}) or process_id
            defs = registry.download_defs_for_value(value)
        elif process_type == "temporal_upsampling":
            defs = _handler_download_defs(core.temporal_upsamplers.find_temporal_upsampler_by_method(process_id))
        else:
            defs = _handler_download_defs(core.audio_processors.find_processor(process_id))
        missing = host.missing_weight_files(defs)
    except Exception:  # noqa: BLE001 - the weight status is informational
        return {"status": "unknown", "missing": []}
    status = "missing" if missing else "installed" if defs else "not_required"
    return {"status": status, "missing": missing}


def _default_multiplier(core: Any, process_type: str, process_id: str, process: dict[str, Any]) -> float | None:
    registry = getattr(core, "spatial_upsamplers" if process_type == "spatial_upsampling" else "temporal_upsamplers", None)
    try:
        if registry is not None:
            return float(registry.default_multiplier_for_method(process_id))
    except Exception:  # noqa: BLE001 - fall back to the first declared scale
        pass
    enum = next((p.get("enum") for p in process["parameters"] if p.get("name") == MULTIPLIER), None) or []
    return next((float(v) for v in enum if isinstance(v, (int, float)) and not isinstance(v, bool)), None)


def _adapt_process(core: Any, raw: dict[str, Any]) -> dict[str, Any]:
    process = _jsonable(raw)
    parameters = []
    for parameter in process.get("parameters") or []:
        if not isinstance(parameter, dict) or not str(parameter.get("name") or "").strip():
            continue
        parameter.setdefault("type", "string")
        if process["type"] in AUDIO_PROCESS_TYPES:
            parameter.update(AUDIO_MEDIA_PARAMETERS.get(parameter["name"], {}))
        parameters.append(parameter)
    process["parameters"] = parameters
    process["media"] = []
    process["weights"] = _weights_status(core, process["type"], process["id"])
    if any(p["name"] == MULTIPLIER for p in parameters):
        process["default_multiplier"] = _default_multiplier(core, process["type"], process["id"], process)
    return process


def _collect_processes(core: Any, errors: list[str]) -> list[dict[str, Any]]:
    """Every registered post-processor for the graph media kinds; a processor shared by media kinds is merged."""
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for media in GRAPH_MEDIA:
        try:
            raw_processes = core.query_processes(media, enabled_only=False)
        except Exception as exc:  # noqa: BLE001 - one registry must not hide the others
            errors.append(f"{media} processors: {type(exc).__name__}: {exc}")
            continue
        for raw in raw_processes:
            if not isinstance(raw, dict) or raw.get("type") not in PROCESS_TYPE_IDS or not str(raw.get("id") or ""):
                continue
            key = (raw["type"], str(raw["id"]))
            if key in found:
                process = found[key]
            else:
                try:
                    process = _adapt_process(core, raw)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{key[0]} processor {key[1]}: {type(exc).__name__}: {exc}")
                    continue
                found[key] = process
            if media not in process["media"]:
                process["media"].append(media)
    order = {type_id: index for index, type_id in enumerate(PROCESS_TYPE_IDS)}
    return sorted(found.values(), key=lambda process: order[process["type"]])  # stable: WanGP's menu order


def collect_live_catalog() -> ProcessorCatalog:
    """Read the post-processors and control preprocessors of the running WanGP; nothing is loaded or downloaded."""
    if not host.host_loaded():
        return ProcessorCatalog(source="none")
    try:
        core = host.postprocessing_catalog()
        errors: list[str] = []
        processes = _collect_processes(core, errors)
    except Exception as exc:  # noqa: BLE001 - a broken registry must not take the graph routes down
        return ProcessorCatalog(source="error", errors=(f"{type(exc).__name__}: {exc}",), generated_at=time.time())
    preprocessors, preprocessor_errors = collect_preprocessors()
    return ProcessorCatalog(
        processes=tuple(processes),
        preprocessors=tuple(preprocessors),
        source="live",
        errors=tuple(errors + preprocessor_errors),
        generated_at=time.time(),
    )


_provider: Callable[[], ProcessorCatalog] | None = None
_cached: ProcessorCatalog | None = None
_cached_at = 0.0
_lock = threading.Lock()


def set_catalog_provider(provider: Callable[[], ProcessorCatalog] | None) -> None:
    """Inject the catalog source (tests, headless harnesses); ``None`` restores live discovery."""
    global _provider, _cached
    with _lock:
        _provider = provider
        _cached = None


def get_catalog(*, refresh: bool = False) -> ProcessorCatalog:
    """The injected catalog, else a snapshot of the live registries rebuilt every ``CACHE_TTL_SECONDS``."""
    if _provider is not None:
        return _provider()
    global _cached, _cached_at
    with _lock:
        if refresh or _cached is None or time.monotonic() - _cached_at > CACHE_TTL_SECONDS:
            collected = collect_live_catalog()
            if collected.source == "error" and _cached is not None and _cached.source == "live":
                logger.warning("Processor catalog refresh failed, keeping the previous snapshot: %s", collected.errors)
            else:
                _cached = collected
            _cached_at = time.monotonic()
        return _cached
