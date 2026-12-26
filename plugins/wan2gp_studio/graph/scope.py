# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Ancestry and execution scope of Studio IR nodes.

Besides edges, a node depends on the node that declares a variable its params reference (``{{style}}``,
``$name``): the executor substitutes them at run time whether or not an edge connects the two nodes.
"""
from __future__ import annotations

import string
from typing import Any

from .ir import GENERATION_NODE_TYPES
from .nodes import _BRACE_PLACEHOLDER

_TEMPLATE = string.Template("")


def variable_producers(nodes: list[dict[str, Any]]) -> dict[str, str]:
    """Variable name -> id of the node declaring it; the last declaration wins, as it does at run time."""
    producers: dict[str, str] = {}
    for node in nodes:
        node_id = str(node.get("id") or "")
        params = node.get("params") if isinstance(node.get("params"), dict) else {}
        if node.get("type") == "text":
            producers[f"{node_id}.text"] = node_id
        elif node.get("type") == "prompt_enhancer":
            producers[f"{node_id}.text"] = node_id
        elif node.get("type") in GENERATION_NODE_TYPES:
            producers[f"{node_id}.output"] = node_id
        name = str(params.get("output_name") or params.get("variable_name") or "").strip()
        if name:
            producers[name] = node_id
    return producers


def referenced_variables(value: Any) -> set[str]:
    """Names of the ``{{name}}``, ``$name`` and ``${name}`` placeholders in the strings of ``value``."""
    found: set[str] = set()

    def walk(item: Any) -> None:
        if isinstance(item, str):
            found.update(match.group(1) for match in _BRACE_PLACEHOLDER.finditer(item))
            for match in _TEMPLATE.pattern.finditer(item):
                name = match.group("named") or match.group("braced")
                if name:
                    found.add(name)
        elif isinstance(item, dict):
            for child in item.values():
                walk(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                walk(child)

    walk(value)
    return found


def incoming_by_node(edges: list[dict[str, Any]]) -> dict[str, list[tuple[str, str, str]]]:
    """Target node id -> ``[(source port, target port, source node id)]`` in graph order."""
    incoming: dict[str, list[tuple[str, str, str]]] = {}
    for edge in edges or []:
        source = edge.get("source") or {}
        target = edge.get("target") or {}
        incoming.setdefault(str(target.get("node")), []).append((str(source.get("port")), str(target.get("port")), str(source.get("node"))))
    return incoming


def variable_deps(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> dict[str, list[tuple[str, str]]]:
    """Node id -> ``[(variable name, declaring node id)]`` for the placeholders no edge already carries."""
    producers = variable_producers(nodes)
    incoming = incoming_by_node(edges)
    deps: dict[str, list[tuple[str, str]]] = {}
    for node in nodes:
        params = node.get("params") if isinstance(node.get("params"), dict) else {}
        node_id = str(node.get("id") or "")
        wired = {source for _, _, source in incoming.get(node_id, [])}
        deps[node_id] = [
            (name, producers[name])
            for name in sorted(referenced_variables(params))
            if producers.get(name) and producers[name] != node_id and producers[name] not in wired
        ]
    return deps


def upstream_ids(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Node id -> the nodes its output depends on: edge sources and variable producers, each once."""
    incoming = incoming_by_node(edges)
    deps = variable_deps(nodes, edges)
    out: dict[str, list[str]] = {}
    for node in nodes:
        node_id = str(node.get("id") or "")
        ids: list[str] = []
        for _, _, source in incoming.get(node_id, []):
            if source != node_id and source not in ids:
                ids.append(source)
        for _, producer in deps.get(node_id, []):
            if producer not in ids:
                ids.append(producer)
        out[node_id] = ids
    return out


def ancestors(upstream: dict[str, list[str]], node_id: str) -> set[str]:
    """Every node ``node_id`` depends on, directly or through others."""
    seen: set[str] = set()
    stack = list(upstream.get(node_id, []))
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        stack.extend(upstream.get(current, []))
    return seen


def run_scope(nodes: list[dict[str, Any]], edges: list[dict[str, Any]], up_to: str) -> set[str]:
    """The nodes a "run up to ``up_to``" executes: the node and everything it depends on."""
    if str(up_to) not in {str(node.get("id")) for node in nodes}:
        raise ValueError(f"Run-up-to node '{up_to}' is not in the graph.")
    return ancestors(upstream_ids(nodes, edges), str(up_to)) | {str(up_to)}


def induced_subgraph(graph: dict[str, Any], node_ids: set[str]) -> dict[str, Any]:
    """``graph`` reduced to ``node_ids`` and the edges between them; every other key is kept."""
    return {
        **graph,
        "nodes": [node for node in graph.get("nodes") or [] if str(node.get("id")) in node_ids],
        "edges": [
            edge for edge in graph.get("edges") or []
            if str((edge.get("source") or {}).get("node")) in node_ids and str((edge.get("target") or {}).get("node")) in node_ids
        ],
    }
