# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Topological sorting and structural/port/cycle validation for Studio IR graphs."""
from __future__ import annotations

from typing import Any

from .normalize import normalize_graph
from .ports import node_ports, ports_compatible
from .schema import (
    ALL_KNOWN_NODE_TYPES,
    DEFERRED_NODE_REASONS,
    DEFERRED_NODE_TYPES,
    GENERATION_NODE_TYPES,
    LEGACY_SCHEMAS,
    SCHEMA,
)


def topological_order(graph: dict[str, Any]) -> list[str]:
    """Kahn's algorithm preserving declaration order; raises ValueError listing cycle nodes."""
    nodes = [str(n.get("id")) for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")]
    node_set = set(nodes)
    adj: dict[str, list[str]] = {nid: [] for nid in nodes}
    indeg: dict[str, int] = {nid: 0 for nid in nodes}
    for edge in graph.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        src = edge.get("source") or {}
        tgt = edge.get("target") or {}
        s = src.get("node") if isinstance(src, dict) else src
        t = tgt.get("node") if isinstance(tgt, dict) else tgt
        if s in node_set and t in node_set and s != t:
            adj[s].append(t)
            indeg[t] += 1

    order_index = {nid: i for i, nid in enumerate(nodes)}
    queue = [nid for nid in nodes if indeg[nid] == 0]
    queue.sort(key=lambda nid: order_index[nid])
    result: list[str] = []
    while queue:
        nid = queue.pop(0)
        result.append(nid)
        for nxt in adj[nid]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                insert_at = 0
                while insert_at < len(queue) and order_index[queue[insert_at]] < order_index[nxt]:
                    insert_at += 1
                queue.insert(insert_at, nxt)
    if len(result) != len(nodes):
        cycle_nodes = [nid for nid in nodes if nid not in set(result)]
        raise ValueError(f"Graph contains a cycle involving nodes: {', '.join(cycle_nodes)} (cycle_nodes={cycle_nodes})")
    return result


def validate_graph(
    graph: Any,
    model_defs: dict[str, dict[str, Any]] | None = None,
    *,
    require_valid_types: bool = True,
    processor_catalog: Any | None = None,
) -> dict[str, Any]:
    """Validate Studio IR. Returns ``{"ok", "errors", "warnings"}``.

    ``processor_catalog`` (``graph.processors.ProcessorCatalog``) additionally checks ``postprocess``
    nodes against the processors WanGP has registered; without one they are only checked structurally.
    """
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(graph, dict):
        return {"ok": False, "errors": ["Graph must be an object."], "warnings": []}
    try:
        from ..subgraph import expand_graph

        norm = expand_graph(graph, model_defs).graph
    except Exception as exc:
        return {"ok": False, "errors": [f"Invalid graph structure: {exc}"], "warnings": []}

    if graph.get("schema") not in (None, SCHEMA, *LEGACY_SCHEMAS):
        warnings.append(f"Unrecognized schema '{graph.get('schema')}' normalized as Studio IR.")

    nodes_by_id = {n["id"]: n for n in norm["nodes"]}
    ports_by_node: dict[str, dict[str, dict[str, Any]]] = {}
    for node in norm["nodes"]:
        ntype = node["type"]
        if ntype not in ALL_KNOWN_NODE_TYPES:
            errors.append(f"Node {node['id']} has unknown type '{ntype}'.")
            ports_by_node[node["id"]] = {}
            continue
        if ntype in DEFERRED_NODE_TYPES:
            errors.append(f"Node {node['id']} type '{ntype}' is deferred and not executable in this release: {DEFERRED_NODE_REASONS[ntype]}")
        if ntype in GENERATION_NODE_TYPES:
            model_type = str(node["params"].get("model_type") or "").strip()
            if not model_type:
                errors.append(f"Generation node {node['id']} ({ntype}) requires params.model_type.")
            elif model_defs is not None and model_type not in model_defs:
                errors.append(f"Generation node {node['id']} references unknown model_type '{model_type}'.")
        ports_by_node[node["id"]] = node_ports(node, model_defs)

    incoming_target_ports: set[tuple[str, str]] = set()
    #: postprocess node id -> [kind of media feeding its ``media`` input, has a connected ``audio`` input]
    postprocess_inputs: dict[str, list[Any]] = {}
    for edge in norm["edges"]:
        s = edge["source"]
        t = edge["target"]
        if s["node"] not in nodes_by_id or t["node"] not in nodes_by_id:
            errors.append(f"Edge {edge['id']} references missing node ({s['node']} -> {t['node']}).")
            continue
        src_ports = ports_by_node.get(s["node"], {})
        tgt_ports = ports_by_node.get(t["node"], {})
        if not src_ports and nodes_by_id[s["node"]]["type"] not in ALL_KNOWN_NODE_TYPES:
            continue
        if not tgt_ports and nodes_by_id[t["node"]]["type"] not in ALL_KNOWN_NODE_TYPES:
            continue
        sp = src_ports.get(s["port"])
        tp = tgt_ports.get(t["port"])
        if sp is None:
            errors.append(f"Edge {edge['id']}: source port '{s['port']}' does not exist on node {s['node']} ({nodes_by_id[s['node']]['type']}).")
            continue
        if tp is None:
            errors.append(f"Edge {edge['id']}: target port '{t['port']}' does not exist on node {t['node']} ({nodes_by_id[t['node']]['type']}).")
            continue
        if s["node"] == t["node"]:
            errors.append(f"Edge {edge['id']}: self-loop on node {s['node']} is not allowed.")
        if not ports_compatible(sp, tp):
            errors.append(
                f"Edge {edge['id']} connects incompatible ports: {s['port']} ({sp.get('type')}) -> {t['port']} ({tp.get('type')})."
            )
        if nodes_by_id[t["node"]]["type"] == "postprocess":
            context = postprocess_inputs.setdefault(t["node"], [None, False])
            if t["port"] == "media" and str(sp.get("type") or "") in ("image", "video", "audio"):
                context[0] = str(sp["type"])
            if t["port"] == "audio":
                context[1] = True
        key = (t["node"], t["port"])
        if key in incoming_target_ports and not tp.get("variadic") and not tp.get("config_kind"):
            warnings.append(f"Multiple incoming edges on non-variadic input port {t['port']} of node {t['node']} (last value wins).")
        incoming_target_ports.add(key)
        if not nodes_by_id[s["node"]]["enabled"] and not tp.get("optional", True) and not nodes_by_id[t["node"]]["enabled"]:
            pass
        elif not nodes_by_id[s["node"]]["enabled"]:
            warnings.append(
                f"Edge {edge['id']} feeds node {t['node']} from disabled node {s['node']} — its output is unavailable at runtime."
            )

    if processor_catalog is not None:
        for node in norm["nodes"]:
            if node["type"] == "postprocess":
                media_kind, audio_connected = postprocess_inputs.get(node["id"], [None, False])
                errors.extend(
                    processor_catalog.postprocess_problems(node, media_kind=media_kind, audio_connected=audio_connected)
                )

    try:
        topological_order(norm)
    except ValueError as exc:
        errors.append(str(exc))

    return {"ok": not errors, "errors": errors, "warnings": warnings}
