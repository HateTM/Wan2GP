# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Flatten Studio IR macro (``subgraph``) nodes into plain v1 nodes (WF-004)."""
from __future__ import annotations

import copy
import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

from ..ir import node_ports
from ..ir.normalize import normalize_graph
from ..scope import ancestors, run_scope, upstream_ids
from .interface import normalize_interface

MAX_SUBGRAPH_DEPTH = 8
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([^}\s]+)\s*\}\}")


@dataclass
class MacroExpansion:
    graph: dict[str, Any]
    macro_children: dict[str, list[str]] = field(default_factory=dict)
    owner: dict[str, str] = field(default_factory=dict)


def _rewrite_value(value: Any, id_map: dict[str, str]) -> Any:
    if isinstance(value, str):
        def repl(match: re.Match[str]) -> str:
            key = match.group(1)
            head, sep, rest = key.partition(".")
            if sep and head in id_map:
                return "{{" + f"{id_map[head]}.{rest}" + "}}"
            return match.group(0)
        return _PLACEHOLDER_RE.sub(repl, value)
    if isinstance(value, dict):
        return {k: _rewrite_value(v, id_map) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_rewrite_value(v, id_map) for v in value]
    return copy.deepcopy(value)


def _edge_id(src_node: str, src_port: str, tgt_node: str, tgt_port: str) -> str:
    text = f"{src_node}:{src_port}->{tgt_node}:{tgt_port}"
    return "e_" + hashlib.blake2b(text.encode("utf-8"), digest_size=8).hexdigest()


class _Expander:
    def __init__(self, model_defs: dict[str, dict[str, Any]] | None, max_depth: int) -> None:
        self.model_defs = model_defs
        self.max_depth = max_depth
        self.owner: dict[str, str] = {}
        self.macro_children: dict[str, list[str]] = {}
        self.collected_settings: dict[str, Any] = {}

    def expand(self, norm: dict[str, Any]) -> MacroExpansion:
        outer_settings = copy.deepcopy(norm.get("graph_settings") or {})
        nodes, edges, _, _ = self._container(norm["nodes"], norm["edges"], "", True, 0, {}, "", "")
        flat = normalize_graph({
            **norm,
            "nodes": nodes,
            "edges": edges,
            "graph_settings": {**self.collected_settings, **outer_settings},
        })
        return MacroExpansion(graph=flat, macro_children=self.macro_children, owner=self.owner)

    def _leaf_targets(
        self,
        macro_full_id: str,
        kind: str,
        binding_node: str,
        binding_port: str,
        by_local: dict[str, dict[str, Any]],
        full_ids: dict[str, str],
        child_ep: dict[str, dict[str, Any]],
    ) -> list[tuple[str, str]]:
        if binding_node in child_ep:
            eps = child_ep[binding_node]["in" if kind == "in" else "out"].get(binding_port)
            if not eps:
                raise ValueError(f"Subgraph node '{macro_full_id}': nested macro '{binding_node}' has no {kind} port '{binding_port}'.")
            return [eps] if kind == "out" else list(eps)
        node = by_local.get(binding_node)
        if node is None:
            raise ValueError(f"Subgraph node '{macro_full_id}': {kind} binding references missing node '{binding_node}'.")
        port_def = node_ports(node, self.model_defs).get(binding_port)
        if port_def is None or port_def.get("direction") != kind:
            raise ValueError(f"Subgraph node '{macro_full_id}': unknown {kind} port '{binding_port}' on node '{binding_node}'.")
        return [(full_ids[binding_node], binding_port)]

    def _container(
        self,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        prefix: str,
        enabled_flag: bool,
        depth: int,
        overrides: dict[str, Any],
        top_macro: str,
        root_label: str,
        interface: dict[str, Any] | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, list[tuple[str, str]]], dict[str, tuple[str, str]]]:
        norm = normalize_graph({"nodes": nodes, "edges": edges})
        by_local = {n["id"]: n for n in norm["nodes"]}
        full_ids = {nid: f"{prefix}{nid}" for nid in by_local}
        out_nodes: list[dict[str, Any]] = []
        out_edges: list[dict[str, Any]] = []
        child_ep: dict[str, dict[str, Any]] = {}
        label = root_label or "root graph"

        for local_id, node in by_local.items():
            full_id = full_ids[local_id]
            eff_enabled = bool(enabled_flag and node.get("enabled", True))
            if node["type"] != "subgraph":
                params = copy.deepcopy(node.get("params") or {})
                prefix_key = local_id + "."
                for key, value in overrides.items():
                    if str(key).startswith(prefix_key):
                        params[str(key)[len(prefix_key):]] = copy.deepcopy(value)
                out_nodes.append({
                    **copy.deepcopy(node),
                    "id": full_id,
                    "enabled": eff_enabled,
                    "params": _rewrite_value(params, full_ids),
                })
                if top_macro:
                    self.owner[full_id] = top_macro
                    self.macro_children.setdefault(top_macro, []).append(full_id)
                continue

            if depth + 1 > self.max_depth:
                raise ValueError(f"Subgraph node '{full_id}' exceeds maximum nesting depth ({self.max_depth}).")
            payload = (node.get("params") or {}).get("subgraph") if isinstance(node.get("params"), dict) else None
            if not isinstance(payload, dict) or not isinstance(payload.get("graph"), dict):
                raise ValueError(f"Subgraph node '{full_id}' is missing its embedded subgraph graph.")
            inner_norm = normalize_graph(payload["graph"])
            if not inner_norm["nodes"]:
                raise ValueError(f"Subgraph node '{full_id}' has an empty inner graph.")
            sub_interface, problems = normalize_interface(payload.get("interface"), inner_norm, self.model_defs)
            if problems:
                raise ValueError(f"Subgraph node '{full_id}' has invalid interface: " + "; ".join(problems))

            for key, value in (inner_norm.get("graph_settings") or {}).items():
                self.collected_settings.setdefault(key, value)

            child_overrides = (node.get("params") or {}).get("overrides")
            root_id = top_macro or full_id
            sub_nodes, sub_edges, in_ep, out_ep = self._container(
                inner_norm["nodes"],
                inner_norm["edges"],
                full_id + "/",
                eff_enabled,
                depth + 1,
                child_overrides if isinstance(child_overrides, dict) else {},
                root_id,
                full_id,
                interface=sub_interface,
            )
            out_nodes.extend(sub_nodes)
            out_edges.extend(sub_edges)
            child_ep[local_id] = {"in": in_ep, "out": out_ep}

        seen_edges: set[tuple[str, str, str, str]] = set()
        for edge in norm["edges"]:
            s_node, s_port = edge["source"]["node"], edge["source"]["port"]
            t_node, t_port = edge["target"]["node"], edge["target"]["port"]
            if s_node not in by_local or t_node not in by_local:
                continue
            if s_node in child_ep:
                src_list = child_ep[s_node]["out"].get(s_port)
                if src_list is None:
                    raise ValueError(f"Edge {edge['id']} references unknown output port '{s_port}' on macro node '{s_node}' in {label}.")
                src_pairs = [src_list]
            else:
                src_pairs = [(full_ids[s_node], s_port)]
            if t_node in child_ep:
                tgt_list = child_ep[t_node]["in"].get(t_port)
                if tgt_list is None:
                    raise ValueError(f"Edge {edge['id']} references unknown input port '{t_port}' on macro node '{t_node}' in {label}.")
                tgt_pairs = tgt_list
            else:
                tgt_pairs = [(full_ids[t_node], t_port)]

            for sf, sp in src_pairs:
                for tf, tp in tgt_pairs:
                    key = (sf, sp, tf, tp)
                    if key in seen_edges:
                        continue
                    seen_edges.add(key)
                    out_edges.append({
                        "id": _edge_id(sf, sp, tf, tp),
                        "source": {"node": sf, "port": sp},
                        "target": {"node": tf, "port": tp},
                    })

        self_in: dict[str, list[tuple[str, str]]] = {}
        self_out: dict[str, tuple[str, str]] = {}
        if interface is not None:
            for entry in interface["inputs"]:
                pairs: list[tuple[str, str]] = []
                for t in entry["targets"]:
                    pairs.extend(self._leaf_targets(
                        root_label, "in", t["node"], t["port"], by_local, full_ids, child_ep,
                    ))
                self_in[entry["name"]] = pairs
            for entry in interface["outputs"]:
                pairs = self._leaf_targets(
                    root_label, "out", entry["source"]["node"], entry["source"]["port"],
                    by_local, full_ids, child_ep,
                )
                self_out[entry["name"]] = pairs[0]

        return out_nodes, out_edges, self_in, self_out


def expand_graph(
    graph: dict[str, Any],
    model_defs: dict[str, dict[str, Any]] | None = None,
    *,
    max_depth: int = MAX_SUBGRAPH_DEPTH,
) -> MacroExpansion:
    """Flatten all ``subgraph`` macro nodes into plain v1 nodes. Pure and idempotent."""
    norm = normalize_graph(graph)
    if not any(n["type"] == "subgraph" for n in norm["nodes"]):
        return MacroExpansion(graph=norm, macro_children={}, owner={})
    return _Expander(model_defs, max_depth).expand(norm)


def scope_for_up_to(flat_graph: dict[str, Any], macro_children: dict[str, list[str]], up_to: str) -> set[str]:
    """Node scope for ``up_to`` on an expanded graph; ``up_to`` may be a top-level macro node id."""
    nodes, edges = flat_graph.get("nodes") or [], flat_graph.get("edges") or []
    if str(up_to) in macro_children:
        ids = macro_children[str(up_to)]
        if not ids:
            raise ValueError(f"Run-up-to macro node '{up_to}' has no executable inner nodes.")
        upstream = upstream_ids(nodes, edges)
        scope: set[str] = set()
        for nid in ids:
            scope |= ancestors(upstream, nid)
        return scope | set(ids)
    return run_scope(nodes, edges, str(up_to))
