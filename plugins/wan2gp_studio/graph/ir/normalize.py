# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Normalization of Studio IR v1 graphs and migration of legacy fork schemas."""
from __future__ import annotations

import copy
import uuid
from typing import Any

from .schema import (
    GENERATION_NODE_TYPES,
    SCHEMA,
    VERSION,
    _as_float,
    _canonical_type,
    default_title,
)


def normalize_graph(graph: Any) -> dict[str, Any]:
    """Normalize IR (or IR-like dict) into canonical ``wan2gp-studio-graph`` v1."""
    if not isinstance(graph, dict):
        raise ValueError("Graph must be a JSON object.")
    nodes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, raw in enumerate(graph.get("nodes") or []):
        if not isinstance(raw, dict):
            continue
        node_id = str(raw.get("id") or f"n{idx + 1}").strip() or f"n{idx + 1}"
        if node_id in seen_ids:
            suffix = 2
            base = node_id
            while f"{base}_{suffix}" in seen_ids:
                suffix += 1
            node_id = f"{base}_{suffix}"
        seen_ids.add(node_id)
        ntype = _canonical_type(raw.get("type"))
        params = copy.deepcopy(raw.get("params")) if isinstance(raw.get("params"), dict) else {}
        if isinstance(raw.get("poseCamera"), dict) and "poseCamera" not in params:
            params["poseCamera"] = copy.deepcopy(raw["poseCamera"])
        pos = raw.get("position") if isinstance(raw.get("position"), dict) else {}
        if isinstance(raw.get("position"), (list, tuple)) and len(raw["position"]) >= 2:
            pos = {"x": raw["position"][0], "y": raw["position"][1]}
        nodes.append({
            "id": node_id,
            "type": ntype,
            "title": str(raw.get("title") or default_title(ntype)),
            "enabled": bool(raw.get("enabled", True)),
            "position": {"x": _as_float(pos.get("x"), 80 + idx * 40), "y": _as_float(pos.get("y"), 120 + (idx % 4) * 60)},
            "params": params,
            **({"ui": copy.deepcopy(raw["ui"])} if isinstance(raw.get("ui"), dict) else {}),
        })
    node_ids = {n["id"] for n in nodes}
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str, str]] = set()
    for idx, raw in enumerate(graph.get("edges") or []):
        if not isinstance(raw, dict):
            continue
        src = raw.get("source") if isinstance(raw.get("source"), dict) else {}
        tgt = raw.get("target") if isinstance(raw.get("target"), dict) else {}
        src_node = str(src.get("node") or raw.get("sourceNode") or "").strip()
        tgt_node = str(tgt.get("node") or raw.get("targetNode") or "").strip()
        src_port = str(src.get("port") or raw.get("sourceHandle") or "").strip()
        tgt_port = str(tgt.get("port") or raw.get("targetHandle") or "").strip()
        if isinstance(raw.get("source"), str):
            src_node = raw["source"]
        if isinstance(raw.get("target"), str):
            tgt_node = raw["target"]
        if not src_node or not tgt_node or src_node not in node_ids or tgt_node not in node_ids:
            continue
        key = (src_node, src_port, tgt_node, tgt_port)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        edges.append({
            "id": str(raw.get("id") or f"e{idx + 1}-{uuid.uuid4().hex[:6]}"),
            "source": {"node": src_node, "port": src_port},
            "target": {"node": tgt_node, "port": tgt_port},
        })

    out: dict[str, Any] = {
        "schema": SCHEMA,
        "version": VERSION,
        "id": str(graph.get("id") or uuid.uuid4().hex),
        "name": str(graph.get("name") or "Workflow"),
        "nodes": nodes,
        "edges": edges,
        "groups": copy.deepcopy(graph.get("groups")) if isinstance(graph.get("groups"), list) else [],
        "graph_settings": copy.deepcopy(graph.get("graph_settings")) if isinstance(graph.get("graph_settings"), dict)
        else (copy.deepcopy(graph.get("settings")) if isinstance(graph.get("settings"), dict) else {}),
    }
    if "ui" in graph and isinstance(graph["ui"], dict):
        out["ui"] = copy.deepcopy(graph["ui"])
    if "unsupported" in graph and isinstance(graph["unsupported"], dict):
        out["unsupported"] = copy.deepcopy(graph["unsupported"])
    return out


def normalize_legacy_graph(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Migrate legacy fork IR (``wan2gp-wanflow-ui`` / ``wan2gp-workflows-v2``) into Studio IR."""
    report: dict[str, Any] = {"migrated": False, "from_schema": payload.get("schema"), "remapped_ports": []}
    if not isinstance(payload, dict):
        raise ValueError("Legacy graph must be an object.")
    legacy_nodes = payload.get("nodes") if isinstance(payload.get("nodes"), list) else []
    node_types_by_id = {str(n.get("id")): _canonical_type(n.get("type")) for n in legacy_nodes if isinstance(n, dict)}

    def remap_port(target_node_id: str, port: str) -> str:
        ntype = node_types_by_id.get(target_node_id, "")
        if ntype in GENERATION_NODE_TYPES:
            mapped = {
                "image": "image_start" if ntype != "edit_image" else "image_guide",
                "video": "video_guide",
                "mask": "image_mask" if ntype in ("generate_image", "edit_image", "inpaint_image") else "video_mask",
                "references": "image_refs",
                "reference_videos": "video_guide",
                "end_frame": "image_end",
                "audio": "audio_guide",
            }.get(port, port)
            if mapped != port:
                report["remapped_ports"].append({"node": target_node_id, "from": port, "to": mapped})
            return mapped
        return port

    working = copy.deepcopy(payload)
    new_edges = []
    for edge in working.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        src = edge.get("source") if isinstance(edge.get("source"), dict) else {}
        tgt = edge.get("target") if isinstance(edge.get("target"), dict) else {}
        src_node = str(src.get("node") or "")
        tgt_node = str(tgt.get("node") or "")
        new_edges.append({
            **edge,
            "source": {"node": src_node, "port": str(src.get("port") or "")},
            "target": {"node": tgt_node, "port": remap_port(tgt_node, str(tgt.get("port") or ""))},
        })
    working["edges"] = new_edges

    gs = working.get("graph_settings")
    if not isinstance(gs, dict) or not gs:
        legacy_settings = working.get("settings") if isinstance(working.get("settings"), dict) else {}
        gs = {k: v for k, v in legacy_settings.items() if k in ("unload_on_model_change", "unload_around_heavy_processing", "unload_models", "unload_each_model")}
    working["graph_settings"] = gs
    normalized = normalize_graph(working)
    legacy_s = payload.get("settings") if isinstance(payload.get("settings"), dict) else {}
    for flag in ("unload_on_model_change", "unload_around_heavy_processing", "unload_models", "unload_each_model"):
        if flag in legacy_s and flag not in normalized["graph_settings"]:
            normalized["graph_settings"][flag] = legacy_s[flag]
    report["migrated"] = True
    return normalized, report
