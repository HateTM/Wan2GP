"""Thread-based run manager for Studio native graph execution.

Mirrors the proven lifecycle invariants of WorkflowCompat while depending only
on Studio's own ``executor.execute_graph``.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any

from .executor import execute_graph
from .ir import GENERATION_NODE_TYPES, normalize_graph, topological_order, validate_graph
from .processors import get_catalog

logger = logging.getLogger(__name__)

MAX_ACTIVE_RUNS = 3
TERMINAL_STATUSES = {"completed", "failed", "cancelled"}

_MEDIA_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".mp4", ".webm", ".mkv", ".mov", ".wav", ".mp3", ".flac", ".ogg",
}


class GraphRunLimitError(RuntimeError):
    pass


class GraphRunConflictError(RuntimeError):
    pass


class GraphSessionUnavailableError(RuntimeError):
    pass


def _is_media_file_str(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    ext = os.path.splitext(value)[1].lower()
    return ext in _MEDIA_EXTENSIONS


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


class GraphRunner:
    def __init__(
        self,
        plugin: Any,
        *,
        output_root: str | Path,
        session_provider: Any = None,
        on_finished: Any = None,
        on_output_file: Any = None,
    ) -> None:
        self.plugin = plugin
        self._output_root = Path(output_root)
        self._session_provider = session_provider or getattr(plugin, "get_session", None)
        self._on_finished = on_finished
        self._on_output_file = on_output_file
        self._lock = threading.RLock()
        self._runs: dict[str, dict[str, Any]] = {}
        self._run_order: list[str] = []

    @property
    def output_root(self) -> Path:
        self._output_root.mkdir(parents=True, exist_ok=True)
        return self._output_root

    def _emit(self, record: dict[str, Any], kind: str, data: Any = None) -> None:
        with self._lock:
            record["events"].append({
                "id": record["next_event"],
                "kind": kind,
                "data": data,
                "timestamp": time.time(),
            })
            record["next_event"] += 1
            record["updated_at"] = time.time()

    def _model_defs(self) -> dict[str, dict[str, Any]]:
        provider = getattr(self.plugin, "get_graph_model_defs", None)
        if callable(provider):
            try:
                got = provider()
                if isinstance(got, dict):
                    return got
            except Exception:
                pass
        return {}

    def start_run(self, graph: dict[str, Any], inputs: Any = None) -> dict[str, Any]:
        if not callable(self._session_provider):
            raise GraphSessionUnavailableError("WanGP session provider is unavailable.")
        try:
            session = self._session_provider()
        except Exception as exc:
            raise GraphSessionUnavailableError(f"Could not acquire WanGP session: {exc}") from exc
        if session is None:
            raise GraphSessionUnavailableError("WanGP session is not available (503).")

        norm = normalize_graph(graph)
        catalog = get_catalog()
        validation = validate_graph(norm, self._model_defs() or None, processor_catalog=catalog)
        if not validation["ok"]:
            raise ValueError("; ".join(validation["errors"]) or "Invalid workflow graph.")

        with self._lock:
            active = sum(1 for r in self._runs.values() if r.get("status") not in TERMINAL_STATUSES)
            if active >= MAX_ACTIVE_RUNS:
                raise GraphRunLimitError(
                    f"Too many active graph runs ({active}/{MAX_ACTIVE_RUNS}). Cancel one first."
                )
            run_id = uuid.uuid4().hex
            record: dict[str, Any] = {
                "id": run_id,
                "engine": "studio-native",
                "status": "running",
                "progress": 0,
                "message": "Starting graph run…",
                "phase": "starting",
                "nodes": {
                    node["id"]: ("queued" if node.get("enabled", True) else "skipped")
                    for node in norm.get("nodes") or []
                },
                "node_progress": {node["id"]: 0.0 for node in norm.get("nodes") or []},
                "node_files": {},
                "outputs": [],
                "variables": {},
                "errors": [],
                "generation_started": False,
                "cancel_requested": False,
                "partial": False,
                "created_at": time.time(),
                "updated_at": time.time(),
                "graph_name": str(norm.get("name") or "Workflow"),
                "graph": norm,
                "inputs": inputs if inputs is not None else [],
                "events": deque(maxlen=400),
                "next_event": 1,
            }
            self._runs[run_id] = record
            self._run_order.append(run_id)
            self._prune_runs()

        thread = threading.Thread(
            target=self._run_worker,
            args=(record, norm, inputs if inputs is not None else [], session),
            name=f"studio-graph-{run_id[:8]}",
            daemon=True,
        )
        thread.start()
        return {"run_id": run_id, "status": "running", "nodes": dict(record["nodes"])}

    def _write_output_sidecar(self, path: str | Path, run_id: str, graph_name: str, graph: dict[str, Any]) -> None:
        try:
            resolved = Path(path).resolve()
            root_resolved = self.output_root.resolve()
            if not resolved.is_relative_to(root_resolved):
                return  # sidecars strictly inside graph_outputs root
            payload = {
                "run_id": run_id,
                "engine": "studio-native",
                "graph_name": graph_name,
                "graph": graph,
                "saved_at": time.time(),
            }
            sidecar = Path(str(resolved) + ".studio.json")
            tmp = sidecar.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, sidecar)
        except Exception as exc:
            logger.warning("graph sidecar write failed for %s: %s", path, exc)

    def _run_worker(self, record: dict[str, Any], graph: dict[str, Any], runtime_inputs: Any, session: Any) -> None:
        node_types = {node["id"]: node["type"] for node in graph.get("nodes") or []}
        node_models = {node["id"]: str((node.get("params") or {}).get("model_type") or "") for node in graph.get("nodes") or []}
        unload_flags = graph_unload_flags(graph)
        last_seen_model = {"type": ""}

        try:
            def on_progress(message: str, overall_pct: float) -> None:
                record["progress"] = max(0, min(100, int(round(overall_pct))))
                record["message"] = str(message or record["message"])
                record["phase"] = "running"
                self._emit(record, "progress", {"progress": record["progress"], "message": record["message"]})

            def on_node(node_id: str, state: str, result: Any) -> None:
                record["nodes"][node_id] = state
                if state == "running" and node_types.get(node_id) in GENERATION_NODE_TYPES:
                    record["generation_started"] = True
                    model_type = node_models.get(node_id, "")
                    if (
                        unload_flags["unload_each_model"]
                        and last_seen_model["type"]
                        and model_type
                        and model_type != last_seen_model["type"]
                    ):
                        self._release_vram_safely()
                    if model_type:
                        last_seen_model["type"] = model_type
                file_name = ""
                if state in ("done", "error", "cancelled") and isinstance(result, dict):
                    for val in result.values():
                        if _is_media_file_str(val):
                            if val not in record["outputs"]:
                                record["outputs"].append(val)
                                self._index_output(val)
                            if not file_name:
                                file_name = os.path.basename(val)
                                record["node_files"][node_id] = file_name
                self._emit(record, "node", {
                    "node_id": node_id,
                    "state": state,
                    "status": state,
                    "progress": record["node_progress"].get(node_id, 0),
                    "file_name": file_name or record["node_files"].get(node_id, ""),
                })

            def on_between_nodes(node: dict[str, Any], _out: Any) -> None:
                if unload_flags["unload_each_model"]:
                    self._release_vram_safely()

            execution = execute_graph(
                session,
                graph,
                runtime_inputs,
                output_root=self.output_root,
                on_progress=on_progress,
                on_node=on_node,
                cancel_check=lambda: bool(record["cancel_requested"]),
                release_unload_model=on_between_nodes if unload_flags["unload_each_model"] else None,
                model_defs=self._model_defs() or None,
                host=self.plugin,
                processor_catalog=get_catalog(),
            )
            # Merge any remaining media outputs.
            for path in list(execution.outputs or []):
                if path not in record["outputs"] and _is_media_file_str(path):
                    record["outputs"].append(path)
                    self._index_output(path)
            record["variables"] = dict(execution.variables or {})
            for out in record["outputs"]:
                self._write_output_sidecar(out, record["id"], str(record["graph_name"]), graph)
            record["status"] = "cancelled" if record["cancel_requested"] else "completed"
            record["partial"] = bool(record["cancel_requested"] and record["outputs"])
            record["progress"] = 100 if record["status"] == "completed" else record["progress"]
            record["phase"] = record["status"]
            record["message"] = record["status"].capitalize()
            self._emit(record, "complete", {
                "status": record["status"],
                "outputs": list(record["outputs"]),
                "partial": record["partial"],
            })
        except InterruptedError as exc:
            for extra in getattr(exc, "partial_outputs", None) or []:
                if extra not in record["outputs"]:
                    record["outputs"].append(extra)
                    self._index_output(extra)
            record["status"] = "cancelled"
            record["partial"] = bool(record["outputs"])
            record["phase"] = "cancelled"
            record["message"] = "Cancelled"
            for node_id, node_state in list(record["nodes"].items()):
                if node_state == "running":
                    record["nodes"][node_id] = "cancelled"
            for out in record["outputs"]:
                self._write_output_sidecar(out, record["id"], str(record["graph_name"]), graph)
            self._emit(record, "complete", {
                "status": "cancelled",
                "outputs": list(record["outputs"]),
                "partial": record["partial"],
            })
        except Exception as exc:  # noqa: BLE001
            record["status"] = "failed"
            record["errors"].append(f"{type(exc).__name__}: {exc}")
            record["message"] = str(exc)
            record["phase"] = "failed"
            record["partial"] = bool(record["outputs"])
            for node_id, node_state in list(record["nodes"].items()):
                if node_state == "running":
                    record["nodes"][node_id] = "error"
            self._emit(record, "error", {"message": str(exc), "errors": list(record["errors"])})
        finally:
            try:
                with self._lock:
                    others_active = any(
                        other is not record and other.get("status") not in TERMINAL_STATUSES
                        for other in self._runs.values()
                    )
                    should_release = False
                    if not others_active:
                        if record["status"] in ("failed", "cancelled") and record.get("generation_started"):
                            should_release = True
                        elif unload_flags["unload_models"]:
                            should_release = True
                    if should_release:
                        self._release_vram_safely()
            except Exception as exc:
                logger.warning("graph VRAM release check failed for run %s: %s", record["id"], exc)

            if self._on_finished is not None:
                try:
                    self._on_finished(self.compact_run(record))
                except Exception as exc:
                    logger.warning("graph run persist failed for %s: %s", record["id"], exc)
            self._emit(record, "closed", {"run_id": record["id"]})

    def _index_output(self, path: str) -> None:
        if callable(self._on_output_file):
            try:
                self._on_output_file(path)
            except Exception:
                pass

    def _release_vram_safely(self) -> None:
        release = getattr(self.plugin, "release_model", None)
        if callable(release):
            try:
                release()
            except Exception as exc:
                logger.warning("plugin.release_model() failed: %s", exc)

    def cancel(self, run_id: str) -> bool:
        with self._lock:
            record = self._runs.get(str(run_id))
            if record is None:
                return False
            if record["status"] not in TERMINAL_STATUSES:
                record["cancel_requested"] = True
                record["message"] = "Cancelling…"
        self._emit(record, "cancel_requested", {"run_id": run_id})
        return True

    def repeat_run(self, run_id: str) -> dict[str, Any]:
        with self._lock:
            record = self._runs.get(str(run_id))
            if record is None:
                raise KeyError(run_id)
            if record["status"] not in TERMINAL_STATUSES:
                raise GraphRunConflictError("Wait for the active graph run to finish before repeating it.")
            graph = record["graph"]
            inputs = record["inputs"]
        return self.start_run(graph, inputs)

    def snapshot(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            record = self._runs.get(str(run_id))
            if record is None:
                return None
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
            }

    def events_after(self, run_id: str, cursor: int) -> tuple[list[dict[str, Any]], int] | None:
        with self._lock:
            record = self._runs.get(str(run_id))
            if record is None:
                return None
            events = [event for event in record["events"] if event["id"] > cursor]
            return events, record["next_event"] - 1

    def compact_run(self, record: dict[str, Any]) -> dict[str, Any]:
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
            "graph": record.get("graph") or None,
            "inputs": record.get("inputs") if isinstance(record.get("inputs"), (list, dict)) else [],
        }

    def run_record(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            record = self._runs.get(str(run_id))
            return self.compact_run(record) if record else None

    def all_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            ids = self._run_order[-max(1, int(limit)):]
            return [
                self.compact_run(self._runs[rid])
                for rid in reversed(ids)
                if rid in self._runs
            ]

    def _prune_runs(self) -> None:
        now = time.time()
        while len(self._run_order) > 80:
            dropped = False
            for rid in list(self._run_order):
                rec = self._runs.get(rid)
                if rec is None or rec.get("status") in TERMINAL_STATUSES and now - rec.get("updated_at", 0) > 3600:
                    self._runs.pop(rid, None)
                    if rid in self._run_order:
                        self._run_order.remove(rid)
                    dropped = True
                    break
            if not dropped:
                break
