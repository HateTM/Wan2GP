"""Builders for the nodes and edges of a template graph on Studio native IR (v1)."""
from __future__ import annotations

from typing import Any


def node(nid: str, ntype: str, title: str, x: float, y: float, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """``params["model_type"]`` is filled by the adapter from the node's ``params["_role"]``."""
    return {
        "id": nid,
        "type": ntype,
        "title": title,
        "enabled": True,
        "position": {"x": x, "y": y},
        "params": params or {},
    }


def edge(eid: str, source: str, source_port: str, target: str, target_port: str) -> dict[str, Any]:
    return {"id": eid, "source": {"node": source, "port": source_port}, "target": {"node": target, "port": target_port}}
