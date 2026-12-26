# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""The record of one graph run: its fields, its public snapshot and its persisted form."""
from __future__ import annotations

import json
import logging
import os
import time
from collections import deque
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})

_MEDIA_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".mp4", ".webm", ".mkv", ".mov", ".wav", ".mp3", ".flac", ".ogg",
}


def is_media_file(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    return os.path.splitext(value)[1].lower() in _MEDIA_EXTENSIONS


def graph_unload_flags(graph: dict[str, Any]) -> dict[str, bool]:
    gs = graph.get("graph_settings") if isinstance(graph.get("graph_settings"), dict) else {}
    legacy = graph.get("settings") if isinstance(graph.get("settings"), dict) else {}
    merged = {**legacy, **gs}
    return {
        "unload_each_model": bool(merged.get("unload_each_model") or merged.get("unload_on_model_change")),
        "unload_models": bool(
            merged.get("unload_models")
            or merged.get("unload_around_heavy_processing")
            or merged.get("unload_each_model")
            or merged.get("unload_on_model_change")
        ),
    }


def write_output_sidecar(root: Path, path: str | Path, run_id: str, graph_name: str, graph: dict[str, Any]) -> None:
    """Save the graph next to an output file (``<file>.studio.json``), only for files inside ``root``."""
    resolved = Path(path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        return  # sidecars strictly inside graph_outputs root
    payload = {"run_id": run_id, "engine": "studio-native", "graph_name": graph_name, "graph": graph, "saved_at": time.time()}
    sidecar = Path(str(resolved) + ".studio.json")
    tmp = sidecar.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, sidecar)


def prune_runs(runs: dict[str, dict[str, Any]], run_order: list[str], *, limit: int = 80) -> None:
    """Drop finished runs an hour old once more than ``limit`` are held; active runs always stay."""
    now = time.time()
    while len(run_order) > limit:
        dropped = False
        for run_id in list(run_order):
            record = runs.get(run_id)
            if record is None or record.get("status") in TERMINAL_STATUSES and now - record.get("updated_at", 0) > 3600:
                runs.pop(run_id, None)
                if run_id in run_order:
                    run_order.remove(run_id)
                dropped = True
                break
        if not dropped:
            break


def new_run_record(
    *,
    run_id: str,
    graph: dict[str, Any],
    inputs: Any,
    scope: set[str] | None = None,
    reuse_cached: bool = False,
    up_to: str | None = None,
    retry_of: str | None = None,
) -> dict[str, Any]:
    """A running record: every node queued, skipped when disabled, excluded when outside ``scope``."""
    nodes: dict[str, str] = {}
    for node in graph.get("nodes") or []:
        node_id = str(node["id"])
        if not node.get("enabled", True):
            nodes[node_id] = "skipped"
        elif scope is not None and node_id not in scope:
            nodes[node_id] = "excluded"
        else:
            nodes[node_id] = "queued"
    now = time.time()
    return {
        "id": run_id,
        "engine": "studio-native",
        "status": "running",
        "progress": 0,
        "message": "Starting graph run…",
        "phase": "starting",
        "nodes": nodes,
        "node_progress": {node_id: 0.0 for node_id in nodes},
        "node_files": {},
        "node_outputs": {},
        "node_hashes": {},
        "reused": [],
        "outputs": [],
        "variables": {},
        "errors": [],
        "generation_started": False,
        "cancel_requested": False,
        "partial": False,
        "created_at": now,
        "updated_at": now,
        "graph_name": str(graph.get("name") or "Workflow"),
        "graph": graph,
        "inputs": inputs if inputs is not None else [],
        "reuse_cached": bool(reuse_cached),
        "up_to": up_to,
        "retry_of": retry_of,
        "failed_node": None,
        "events": deque(maxlen=400),
        "next_event": 1,
    }


def run_snapshot(record: dict[str, Any]) -> dict[str, Any]:
    """The record as the API serves it (without the event buffer)."""
    return {
        "id": record["id"],
        "engine": "studio-native",
        "status": record["status"],
        "progress": record["progress"],
        "message": record["message"],
        "phase": record.get("phase", ""),
        "nodes": dict(record["nodes"]),
        "node_progress": dict(record["node_progress"]),
        "node_files": dict(record.get("node_files") or {}),
        "node_outputs": {node_id: dict(entry) for node_id, entry in (record.get("node_outputs") or {}).items()},
        "node_hashes": dict(record.get("node_hashes") or {}),
        "reused": list(record.get("reused") or []),
        "outputs": list(record["outputs"]),
        "variables": dict(record["variables"]),
        "errors": list(record["errors"]),
        "generation_started": bool(record["generation_started"]),
        "cancel_requested": bool(record["cancel_requested"]),
        "partial": bool(record["partial"]),
        "graph_name": record["graph_name"],
        "graph": record["graph"],
        "created_at": record["created_at"],
        "updated_at": record["updated_at"],
        "reuse_cached": bool(record.get("reuse_cached")),
        "up_to": record.get("up_to"),
        "retry_of": record.get("retry_of"),
        "failed_node": record.get("failed_node"),
    }


def compact_run(record: dict[str, Any]) -> dict[str, Any]:
    """The form kept for history (``studio_runs.json``) and listed in ``/api/tasks``; it carries
    ``node_outputs`` so later runs can reuse the completed nodes."""
    return {
        "id": record["id"],
        "kind": "workflow",
        "engine": "studio-native",
        "status": record["status"],
        "name": record.get("graph_name") or "Workflow",
        "progress": record.get("progress", 0),
        "message": record.get("message", ""),
        "phase": record.get("phase", ""),
        "outputs": list(record.get("outputs") or []),
        "errors": list(record.get("errors") or [])[-3:],
        "generation_started": bool(record.get("generation_started")),
        "partial": bool(record.get("partial")),
        "created_at": record.get("created_at", 0),
        "updated_at": record.get("updated_at", 0),
        "nodes": dict(record.get("nodes") or {}),
        "node_outputs": {node_id: dict(entry) for node_id, entry in (record.get("node_outputs") or {}).items()},
        "graph": record.get("graph") or None,
        "inputs": record.get("inputs") if isinstance(record.get("inputs"), (list, dict)) else [],
        "reuse_cached": bool(record.get("reuse_cached")),
        "up_to": record.get("up_to"),
        "retry_of": record.get("retry_of"),
        "failed_node": record.get("failed_node"),
    }
