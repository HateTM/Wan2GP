"""Import/export adapters for Studio IR, legacy fork graphs and ComfyUI formats.

Adapted from Studio's own workflow_compat.py (Apache-2.0 Studio code, without any
import of wan2gp-wanflow-ui modules).
"""
from __future__ import annotations

import copy
from typing import Any

from .ir import (
    DEFERRED_NODE_REASONS,
    LEGACY_SCHEMAS,
    SCHEMA,
    V1_NODE_TYPES,
    default_title,
    node_ports,
    normalize_graph,
    normalize_legacy_graph,
    validate_graph,
)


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


def _pick_port_by_slot(ports: dict[str, dict[str, Any]], slot: int, direction: str, preferred_name: str | None = None) -> str:
    names = [name for name, p in ports.items() if p.get("direction") == direction]
    if preferred_name and preferred_name in names:
        return preferred_name
    if 0 <= slot < len(names):
        return names[slot]
    return names[0] if names else ""


def _import_comfyui_ui(payload: dict[str, Any], name: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
    unsupported: list[dict[str, Any]] = []
    warnings: list[str] = []
    included_raw: dict[str, dict[str, Any]] = {}
    nodes: list[dict[str, Any]] = []
    key_to_id: dict[str, str] = {}

    for spec in payload.get("nodes") or []:
        if not isinstance(spec, dict) or "id" not in spec:
            continue
        key = str(spec["id"])
        props = spec.get("properties") if isinstance(spec.get("properties"), dict) else {}
        raw_type = str(props.get("studio_type") or spec.get("type") or "")
        studio_params = props.get("studio_params") if isinstance(props.get("studio_params"), dict) else None
        params = copy.deepcopy(studio_params) if studio_params is not None else {}
        if not studio_params:
            widgets = spec.get("widgets_values")
            if raw_type in ("text", "prompt") and isinstance(widgets, list) and widgets:
                params["text"] = widgets[0]
            elif isinstance(widgets, dict):
                params.update(copy.deepcopy(widgets))

        if raw_type not in V1_NODE_TYPES:
            unsupported.append({
                "id": key,
                "type": raw_type or "unknown",
                "class_type": raw_type,
                "reason": DEFERRED_NODE_REASONS.get(
                    raw_type,
                    f"Node class '{raw_type}' is not part of the Studio native graph engine.",
                ),
            })
            continue

        enabled = spec.get("mode", 0) != 4
        pos = spec.get("pos") if isinstance(spec.get("pos"), (list, tuple)) else [0, 0]
        node = {
            "id": f"c{key}" if not key.startswith("c") else key,
            "type": raw_type,
            "title": str(spec.get("title") or default_title(raw_type)),
            "enabled": enabled,
            "position": {"x": float(pos[0]) if len(pos) > 0 else 0.0, "y": float(pos[1]) if len(pos) > 1 else 0.0},
            "params": params,
        }
        node_id = node["id"]
        if node_id in key_to_id.values():
            node_id = f"{node_id}_{len(nodes) + 1}"
            node["id"] = node_id
        included_raw[key] = node
        key_to_id[key] = node_id
        nodes.append(node)

    nodes_by_id = {n["id"]: n for n in nodes}
    edges: list[dict[str, Any]] = []
    for link in payload.get("links") or []:
        if not isinstance(link, list) or len(link) < 5:
            continue
        link_id, src_key, src_slot, tgt_key, tgt_slot = link[0], link[1], link[2], link[3], link[4]
        src_id, tgt_id = key_to_id.get(str(src_key)), key_to_id.get(str(tgt_key))
        if not src_id or not tgt_id:
            continue  # dropped edges touching unsupported nodes are reported in unsupported_nodes
        src_node = nodes_by_id[src_id]
        tgt_node = nodes_by_id[tgt_id]
        src_ports = node_ports(src_node, {})
        tgt_ports = node_ports(tgt_node, {})
        # Prefer exact port names captured at export time in link metadata when available.
        src_port = _pick_port_by_slot(src_ports, int(src_slot), "out")
        tgt_port = _pick_port_by_slot(tgt_ports, int(tgt_slot), "in")
        # Match exported port name by slot index against node_ports order (identical at export and import).
        if not src_port or not tgt_port:
            warnings.append(f"Link {link_id} skipped: ports out of range ({src_port!r} -> {tgt_port!r}).")
            continue
        edges.append({
            "id": f"l{link_id}",
            "source": {"node": src_id, "port": src_port},
            "target": {"node": tgt_id, "port": tgt_port},
        })

    graph = normalize_graph({
        "name": str(name or "ComfyUI UI import"),
        "nodes": nodes,
        "edges": edges,
        "groups": copy.deepcopy(payload.get("groups") or []) if isinstance(payload.get("groups"), list) else [],
    })
    report: dict[str, Any] = {
        "format": "comfyui-ui",
        "unsupported_nodes": unsupported,
        "warnings": warnings,
        "migrated": False,
        "partial": bool(unsupported),
    }
    return graph, report


def _import_comfyui_api(prompt: dict[str, Any], name: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
    unsupported: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    included: set[str] = set()
    key_to_id: dict[str, str] = {}
    for idx, (key, spec) in enumerate(prompt.items()):
        class_type = str(spec.get("class_type") or "")
        raw_inputs = spec.get("inputs") if isinstance(spec.get("inputs"), dict) else {}
        if class_type not in V1_NODE_TYPES:
            unsupported.append({
                "id": str(key),
                "type": class_type or "unknown",
                "class_type": class_type,
                "reason": f"ComfyUI class '{class_type}' has no Studio native node mapping.",
            })
            continue
        params = {k: copy.deepcopy(v) for k, v in raw_inputs.items() if not isinstance(v, list)}
        node = {
            "id": f"c{key}",
            "type": class_type,
            "title": default_title(class_type),
            "enabled": True,
            "position": {"x": 80.0 + (idx % 5) * 260, "y": 120.0 + (idx // 5) * 180},
            "params": params,
        }
        nodes.append(node)
        included.add(str(key))
        key_to_id[str(key)] = node["id"]

    nodes_by_id = {n["id"]: n for n in nodes}
    edges: list[dict[str, Any]] = []
    for key, spec in prompt.items():
        if str(key) not in included:
            continue
        tgt_node = nodes_by_id[f"c{key}"]
        tgt_ports = node_ports(tgt_node, {})
        for in_name, value in (spec.get("inputs") or {}).items():
            if isinstance(value, list) and len(value) >= 2 and str(value[0]) in included:
                src_id = f"c{value[0]}"
                src_ports = node_ports(nodes_by_id[src_id], {})
                src_port = _pick_port_by_slot(src_ports, int(value[1]) if str(value[1]).isdigit() else 0, "out")
                # Prefer matching input port name on target.
                tgt_port = in_name if in_name in tgt_ports else _pick_port_by_slot(tgt_ports, 0, "in", in_name)
                if src_port and tgt_port:
                    edges.append({
                        "id": f"e-{src_id}-{tgt_node['id']}-{len(edges)}",
                        "source": {"node": src_id, "port": src_port},
                        "target": {"node": tgt_node["id"], "port": tgt_port},
                    })

    graph = normalize_graph({"name": str(name or "ComfyUI import"), "nodes": nodes, "edges": edges})
    report = {
        "format": "comfyui-api",
        "unsupported_nodes": unsupported,
        "warnings": [],
        "migrated": False,
        "partial": bool(unsupported),
    }
    return graph, report


def export_comfyui_ui(graph: dict[str, Any]) -> dict[str, Any]:
    """Export Studio IR into ComfyUI UI v0.4 JSON with lossless round-trip metadata."""
    norm = normalize_graph(graph)
    ui_meta = (norm.get("ui") or {}).get("comfyui_ui") if isinstance(norm.get("ui"), dict) else None
    ui_meta = ui_meta if isinstance(ui_meta, dict) else {}

    comfy_nodes: list[dict[str, Any]] = []
    node_key: dict[str, int] = {}
    slot_maps: dict[str, dict[str, list[str]]] = {}
    for idx, node in enumerate(norm["nodes"], start=1):
        key = idx
        node_key[node["id"]] = key
        ports = node_ports(node, {})
        in_names = [name for name, p in ports.items() if p.get("direction") == "in"]
        out_names = [name for name, p in ports.items() if p.get("direction") == "out"]
        slot_maps[node["id"]] = {"in": in_names, "out": out_names}
        in_items = [{"name": name, "type": ports[name]["type"], "link": None} for name in in_names]
        out_items = [{"name": name, "type": ports[name]["type"], "links": []} for name in out_names]
        comfy_nodes.append({
            "_studio_node_id": node["id"],
            "id": key,
            "type": node["type"],
            "title": node.get("title") or default_title(node["type"]),
            "mode": 0 if node.get("enabled", True) else 4,
            "pos": [node["position"]["x"], node["position"]["y"]],
            "size": [300, 180],
            "flags": {},
            "order": idx - 1,
            "properties": {
                "studio_type": node["type"],
                "studio_params": copy.deepcopy(node["params"]),
                "studio_ports": {"in": in_names, "out": out_names},
            },
            "inputs": in_items,
            "outputs": out_items,
            "widgets_values": [],
        })

    links: list[list[Any]] = []
    next_link_id = 0
    for edge in norm["edges"]:
        src_id = edge["source"]["node"]
        tgt_id = edge["target"]["node"]
        src_map = slot_maps.get(src_id, {}).get("out", [])
        tgt_map = slot_maps.get(tgt_id, {}).get("in", [])
        if edge["source"]["port"] not in src_map or edge["target"]["port"] not in tgt_map:
            continue
        src_slot = src_map.index(edge["source"]["port"])
        tgt_slot = tgt_map.index(edge["target"]["port"])
        next_link_id += 1
        src_type = "media"
        links.append([next_link_id, node_key[src_id], src_slot, node_key[tgt_id], tgt_slot, src_type])
        comfy_nodes[node_key[tgt_id] - 1]["inputs"][tgt_slot]["link"] = next_link_id
        comfy_nodes[node_key[src_id] - 1]["outputs"][src_slot]["links"].append(next_link_id)

    for spec in comfy_nodes:
        spec.pop("_studio_node_id", None)

    return {
        "format": "comfyui-ui",
        "version": 0.4,
        "last_node_id": len(comfy_nodes),
        "last_link_id": next_link_id,
        "nodes": comfy_nodes,
        "links": links,
        "groups": copy.deepcopy(ui_meta.get("groups") or norm.get("groups") or []),
        "config": copy.deepcopy(ui_meta.get("config") or {}),
        "extra": {"studio_schema": SCHEMA, **(copy.deepcopy(ui_meta.get("extra") or {}))},
    }


def import_payload(
    payload: Any,
    name: str | None = None,
    model_defs: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Unified import -> (normalized graph, report). Raises GraphImportError with report on failure."""
    report: dict[str, Any] = {}
    if not isinstance(payload, dict):
        raise GraphImportError("Import payload must be a JSON object.", {"errors": ["Payload is not an object."]})

    # ComfyUI UI may carry schema-less wrapper with prompt: prefer explicit format detection.
    if looks_like_comfyui_ui(payload) or looks_like_comfyui_api(payload):
        if looks_like_comfyui_api(payload):
            prompt_map = payload["prompt"] if isinstance(payload.get("prompt"), dict) else payload
            graph, report = _import_comfyui_api(prompt_map, name)
        else:
            graph, report = _import_comfyui_ui(payload, name)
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

    # Partial import rule: remaining graph must still be valid IR.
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



