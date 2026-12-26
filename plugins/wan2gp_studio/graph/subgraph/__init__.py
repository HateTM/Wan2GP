# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Reusable macro/subgraph nodes for Studio IR (WF-004).

A macro node (``type == "subgraph"``) carries a self-contained Studio IR subgraph and a typed
input/output interface inside ``params.subgraph``. Expansion flattens macros into plain v1 nodes
before validation, caching and execution, so the engine and step memoization stay unchanged.
"""
from __future__ import annotations

from .expand import MAX_SUBGRAPH_DEPTH, MacroExpansion, expand_graph, scope_for_up_to
from .interface import build_macro_node, normalize_interface

__all__ = [
    "MAX_SUBGRAPH_DEPTH",
    "MacroExpansion",
    "build_macro_node",
    "expand_graph",
    "normalize_interface",
    "scope_for_up_to",
]
