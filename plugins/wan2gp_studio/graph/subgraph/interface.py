# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Macro interface normalization and selection-to-macro construction (WF-004)."""
from __future__ import annotations

import copy
import re
from typing import Any

from ..ir import SCHEMA, VERSION, node_ports
from ..ir.normalize import normalize_graph

_PORT_NAME_SAFE = re.compile(r"[^A-Za-z0-9_]+")


def clean_port_name(raw: Any, used: set[str], fallback: str = "port") -> str:
    """Readable, deterministic port name unique within ``used`` (mutates ``used``)."""
    base = _PORT_NAME_SAFE.sub("_", str(raw or "").strip()).strip("_") or fallback
    if base[0].isdigit():
        base = f"p_{base}"
    candidate = base
    index = 2
    while candidate in used:
        candidate = f"{base}_{index}"
        index += 1
    used.add(candidate)
    return candidate


def normalize_interface(
    raw_interface: Any,
    inner_graph: dict[str, Any],
    model_defs: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Validate interface bindings against the inner graph; return ``(clean_interface, errors)``."""
    interface = raw_interface if isinstance(raw_interface, dict) else {}
    inner = normalize_graph(inner_graph)
    by_id = {n["id"]: n for n in inner["nodes"]}
    ports_cache = {nid: node_ports(node, model_defs) for nid, node in by_id.items()}
    used_names: set[str] = set()
    clean_inputs: list[dict[str, Any]] = []
    clean_outputs: list[dict[str, Any]] = []
    errors: list[str] = []

    for raw in interface.get("inputs") or []:
        if not isinstance(raw, dict):
            errors.append("Macro interface input entry must be an object.")
            continue
        name = clean_port_name(raw.get("name"), used_names, "input")
        raw_targets = raw.get("targets") if isinstance(raw.get("targets"), list) else []
        if not raw_targets:
            errors.append(f"Macro input '{name}' has no target bindings.")
            continue
        inner_ports: list[dict[str, Any]] = []
        targets: list[dict[str, str]] = []
        for t in raw_targets:
            if not isinstance(t, dict):
                errors.append(f"Macro input '{name}' has an invalid target binding.")
                continue
            t_node, t_port = str(t.get("node") or ""), str(t.get("port") or "")
            if t_node not in by_id:
                errors.append(f"Macro input '{name}' targets missing inner node '{t_node}'.")
                continue
            tp = ports_cache[t_node].get(t_port)
            if tp is None or tp.get("direction") != "in":
                errors.append(f"Macro input '{name}' targets unknown input port '{t_port}' on node {t_node}.")
                continue
            inner_ports.append(tp)
            targets.append({"node": t_node, "port": t_port})
        if not targets:
            continue
        first = inner_ports[0]
        entry: dict[str, Any] = {
            "name": name,
            "type": str(first.get("type") or raw.get("type") or "media"),
            "targets": targets,
            "optional": bool(raw["optional"]) if "optional" in raw else all(bool(p.get("optional", True)) for p in inner_ports),
        }
        if raw.get("variadic") or any(p.get("variadic") for p in inner_ports):
            entry["variadic"] = True
        if first.get("config_kind"):
            entry["config_kind"] = str(first["config_kind"])
        clean_inputs.append(entry)

    for raw in interface.get("outputs") or []:
        if not isinstance(raw, dict):
            errors.append("Macro interface output entry must be an object.")
            continue
        name = clean_port_name(raw.get("name"), used_names, "output")
        source = raw.get("source") if isinstance(raw.get("source"), dict) else {}
        s_node, s_port = str(source.get("node") or ""), str(source.get("port") or "")
        if s_node not in by_id:
            errors.append(f"Macro output '{name}' references missing inner node '{s_node}'.")
            continue
        sp = ports_cache[s_node].get(s_port)
        if sp is None or sp.get("direction") != "out":
            errors.append(f"Macro output '{name}' references unknown output port '{s_port}' on node {s_node}.")
            continue
        entry = {
            "name": name,
            "type": str(sp.get("type") or raw.get("type") or "media"),
            "source": {"node": s_node, "port": s_port},
        }
        if sp.get("config_kind"):
            entry["config_kind"] = str(sp["config_kind"])
        clean_outputs.append(entry)

    return {"inputs": clean_inputs, "outputs": clean_outputs}, errors


def build_macro_node(
    node_id: str,
    title: str,
    graph: dict[str, Any],
    selected_ids: set[str] | list[str],
    *,
    model_defs: dict[str, dict[str, Any]] | None = None,
    position: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Collapse ``selected_ids`` of ``graph`` into one macro node with boundary-derived interface."""
    norm = normalize_graph(graph)
    by_id = {n["id"]: n for n in norm["nodes"]}
    chosen = [nid for nid in (n["id"] for n in norm["nodes"]) if nid in set(selected_ids)]
    if not chosen:
        raise ValueError("Select at least one node to collapse into a macro.")
    chosen_set = set(chosen)
    inner_nodes_raw = [copy.deepcopy(by_id[nid]) for nid in chosen]
    min_x = min(float(n.get("position", {}).get("x", 0.0)) for n in inner_nodes_raw)
    min_y = min(float(n.get("position", {}).get("y", 0.0)) for n in inner_nodes_raw)
    inner_nodes = []
    for node in inner_nodes_raw:
        pos = node.get("position") or {}
        node["position"] = {"x": float(pos.get("x", 0.0)) - min_x + 80.0, "y": float(pos.get("y", 0.0)) - min_y + 80.0}
        inner_nodes.append(node)
    inner_edges = [
        copy.deepcopy(e) for e in norm["edges"]
        if e["source"]["node"] in chosen_set and e["target"]["node"] in chosen_set
    ]
    inner_graph = normalize_graph({
        "schema": SCHEMA,
        "version": VERSION,
        "name": str(title or "Macro") + " (inner)",
        "nodes": inner_nodes,
        "edges": inner_edges,
        "graph_settings": copy.deepcopy(norm.get("graph_settings") or {}),
    })
    inner_by_id = {n["id"]: n for n in inner_graph["nodes"]}
    inner_ports = {nid: node_ports(n, model_defs) for nid, n in inner_by_id.items()}

    used_names: set[str] = set()
    raw_inputs: list[dict[str, Any]] = []
    seen_targets: set[tuple[str, str]] = set()
    raw_outputs: list[dict[str, Any]] = []
    seen_sources: set[tuple[str, str]] = set()
    for edge in norm["edges"]:
        s_node, t_node = edge["source"]["node"], edge["target"]["node"]
        if s_node not in chosen_set and t_node in chosen_set:
            key = (t_node, edge["target"]["port"])
            if key not in seen_targets:
                seen_targets.add(key)
                tp = inner_ports[t_node].get(key[1]) or {}
                raw_inputs.append({
                    "name": clean_port_name(key[1], used_names, "input"),
                    "type": tp.get("type") or "media",
                    "targets": [{"node": key[0], "port": key[1]}],
                })
        elif s_node in chosen_set and t_node not in chosen_set:
            key = (s_node, edge["source"]["port"])
            if key not in seen_sources:
                seen_sources.add(key)
                sp = inner_ports[s_node].get(key[1]) or {}
                raw_outputs.append({
                    "name": clean_port_name(key[1], used_names, "output"),
                    "type": sp.get("type") or "media",
                    "source": {"node": key[0], "port": key[1]},
                })

    # Rebuild names so input and output names share one uniqueness namespace.
    used_names.clear()
    for item in raw_inputs:
        item["name"] = clean_port_name(item["name"], used_names, "input")
    for item in raw_outputs:
        item["name"] = clean_port_name(item["name"], used_names, "output")
    clean, errors = normalize_interface({"inputs": raw_inputs, "outputs": raw_outputs}, inner_graph, model_defs)
    if errors:
        raise ValueError("; ".join(errors))

    macro_pos = position or {"x": round(min_x, 2), "y": round(min_y, 2)}
    macro_node = {
        "id": str(node_id),
        "type": "subgraph",
        "title": str(title or "Macro"),
        "enabled": True,
        "position": {"x": float(macro_pos.get("x", 80.0)), "y": float(macro_pos.get("y", 80.0))},
        "params": {
            "subgraph": {
                "interface": clean,
                "graph": inner_graph,
            },
        },
    }
    return macro_node
