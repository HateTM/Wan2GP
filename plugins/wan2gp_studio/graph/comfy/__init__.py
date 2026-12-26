"""Import/export package for Studio IR, legacy fork graphs and ComfyUI formats.

Modular layout:
- ``registry.py``: Declarative ComfyUI -> Studio IR mapping registry (WF-003).
- ``extractors.py``: Parameter, model_type, upscale, LoRA and unsupported entry helpers.
- ``ui_import.py``: ComfyUI UI v0.4 importer with lossless unsupported preservation (WF-002).
- ``api_import.py``: ComfyUI API prompt importer with lossless unsupported preservation.
- ``exporter.py``: Lossless ComfyUI UI v0.4 exporter.
"""
from __future__ import annotations

from typing import Any

from ..ir import (
    LEGACY_SCHEMAS,
    SCHEMA,
    normalize_graph,
    normalize_legacy_graph,
    validate_graph,
)
from .api_import import import_comfyui_api
from .exporter import export_comfyui_ui
from .registry import (
    DEFAULT_COMFY_REGISTRY,
    ComfyMappingRegistry,
    ComfyNodeMapping,
    extract_io_names,
    extract_widget_dict,
    infer_upscale_method,
    infer_wan2gp_model_type,
    map_sampler_name,
    register_comfy_mapping,
)
from .ui_import import import_comfyui_ui


class GraphImportError(ValueError):
    def __init__(self, message: str, report: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.report = report or {}


def looks_like_comfyui_api(payload: Any) -> bool:
    if not isinstance(payload, dict):
        return False
    for candidate in (payload, payload.get("prompt")):
        if isinstance(candidate, dict) and candidate and all(
            isinstance(v, dict) and "class_type" in v for v in candidate.values()
        ):
            return True
    return False


def looks_like_comfyui_ui(payload: Any) -> bool:
    return (
        isinstance(payload, dict)
        and isinstance(payload.get("nodes"), list)
        and isinstance(payload.get("links"), list)
        and "edges" not in payload
    )


def import_payload(
    payload: Any,
    name: str | None = None,
    model_defs: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Unified import -> (normalized graph, report). Raises GraphImportError with report on failure."""
    report: dict[str, Any] = {}
    if not isinstance(payload, dict):
        raise GraphImportError("Import payload must be a JSON object.", {"errors": ["Payload is not an object."]})

    if looks_like_comfyui_ui(payload) or looks_like_comfyui_api(payload):
        if looks_like_comfyui_api(payload):
            prompt_map = payload["prompt"] if isinstance(payload.get("prompt"), dict) else payload
            graph, report = import_comfyui_api(prompt_map, name, model_defs)
        else:
            graph, report = import_comfyui_ui(payload, name, model_defs)
    else:
        schema = payload.get("schema")
        if schema in LEGACY_SCHEMAS:
            graph, report = normalize_legacy_graph(payload)
            report["format"] = "legacy-wanflow"
            report["unsupported_nodes"] = []
        elif schema == SCHEMA or isinstance(payload.get("nodes"), list):
            try:
                graph = normalize_graph(payload)
            except ValueError as exc:
                raise GraphImportError(str(exc), {"errors": [str(exc)]}) from exc
            report = {
                "format": "studio",
                "unsupported_nodes": [],
                "warnings": [],
                "migrated": schema in LEGACY_SCHEMAS,
                "partial": False,
            }
        else:
            raise GraphImportError(
                "Unrecognized graph JSON: expected Studio IR (schema 'wan2gp-studio-graph'), legacy WanFlow graph, or ComfyUI format.",
                {"errors": ["Unknown graph schema/format."], "schema": schema},
            )

    if name:
        graph["name"] = str(name)

    validation = validate_graph(graph, model_defs)
    report["validation_errors"] = list(validation["errors"])
    report["warnings"] = list(report.get("warnings") or []) + list(validation["warnings"] or [])
    if not validation["ok"] or not graph["nodes"]:
        raise GraphImportError(
            "; ".join(validation["errors"]) if validation["errors"] else "Imported graph has no supported nodes to execute.",
            report,
        )
    report["node_count"] = len(graph["nodes"])
    report["edge_count"] = len(graph["edges"])
    return graph, report


__all__ = [
    "ComfyMappingRegistry",
    "ComfyNodeMapping",
    "DEFAULT_COMFY_REGISTRY",
    "GraphImportError",
    "export_comfyui_ui",
    "extract_io_names",
    "extract_widget_dict",
    "import_comfyui_api",
    "import_comfyui_ui",
    "import_payload",
    "infer_upscale_method",
    "infer_wan2gp_model_type",
    "looks_like_comfyui_api",
    "looks_like_comfyui_ui",
    "map_sampler_name",
    "register_comfy_mapping",
]
