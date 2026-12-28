"""Thread-based run manager for Studio native graph execution.

Mirrors the proven lifecycle invariants of WorkflowCompat while depending only
on Studio's own ``executor.execute_graph``.
"""
from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .cache import OutputReuse, cache_index, content_hashes, reuse_plan
from .executor import execute_graph
from .exec_support import HostAdapter
from .ir import GENERATION_NODE_TYPES, normalize_graph, topological_order, validate_graph
from .processors import get_catalog
from .run_record import (
    TERMINAL_STATUSES,
    compact_run,
    graph_unload_flags,
    is_media_file,
    new_run_record,
    prune_runs,
    run_snapshot,
    write_output_sidecar,
)
from .scope import induced_subgraph
from .subgraph import expand_graph, scope_for_up_to

logger = logging.getLogger(__name__)

MAX_ACTIVE_RUNS = 3


class GraphRunLimitError(RuntimeError):
    pass


class GraphRunConflictError(RuntimeError):
    pass


class GraphSessionUnavailableError(RuntimeError):
    pass


class GraphRunner:
    def __init__(
        self,
        plugin: Any,
        *,
        output_root: str | Path,
        session_provider: Any = None,
        on_finished: Any = None,
        on_output_file: Any = None,
        history_provider: Any = None,
    ) -> None:
        self.plugin = plugin
        self._output_root = Path(output_root)
        self._session_provider = session_provider or getattr(plugin, "get_session", None)
        self._on_finished = on_finished
        self._on_output_file = on_output_file
        #: Returns the runs persisted before this process started; their completed nodes stay reusable.
        self._history_provider = history_provider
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

    def _history_runs(self) -> list[dict[str, Any]]:
        """Every run that may hold reusable outputs: those in memory and those persisted earlier."""
        with self._lock:
            runs = [self.compact_run(record) for record in self._runs.values()]
        known = {run.get("id") for run in runs}
        if callable(self._history_provider):
            try:
                runs.extend(
                    run for run in self._history_provider()
                    if isinstance(run, dict) and run.get("id") and run.get("id") not in known
                )
            except Exception as exc:
                logger.warning("graph run history read failed: %s", exc)
        return runs

    def _cache_index(self) -> dict[str, dict[str, Any]]:
        return cache_index(self._history_runs())

    def start_run(
        self,
        graph: dict[str, Any],
        inputs: Any = None,
        *,
        reuse_cached: bool = False,
        up_to: str | None = None,
        base: dict[str, dict[str, Any]] | None = None,
        retry_of: str | None = None,
    ) -> dict[str, Any]:
        """Start a run of ``graph``.

        ``reuse_cached`` lets deterministic nodes take the matching output of an earlier run instead of
        running. ``up_to`` limits the run to that node and what it depends on. ``base`` holds the completed
        node outputs of the run ``retry_of`` continues (``retry_run``).
        """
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
        model_defs = self._model_defs() or None
        try:
            expansion = expand_graph(norm, model_defs)
            flat = expansion.graph
            scope = scope_for_up_to(flat, expansion.macro_children, str(up_to)) if up_to else None
            topological_order(flat)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        executed = induced_subgraph(flat, scope) if scope is not None else flat
        if not executed.get("nodes"):
            raise ValueError("Add a node or choose a template to start the workflow.")
        validation = validate_graph(executed, model_defs, processor_catalog=catalog)
        if not validation["ok"]:
            raise ValueError("; ".join(validation["errors"]) or "Invalid workflow graph.")

        display_scope = None
        if scope is not None:
            display_scope = {
                n["id"] for n in norm["nodes"]
                if n["id"] in scope or any(cid in scope for cid in expansion.macro_children.get(n["id"], []))
            }
        reuse = None
        if reuse_cached or base:
            reuse = OutputReuse(self._cache_index() if reuse_cached else None, base=base)

        with self._lock:
            active = sum(1 for r in self._runs.values() if r.get("status") not in TERMINAL_STATUSES)
            if active >= MAX_ACTIVE_RUNS:
                raise GraphRunLimitError(
                    f"Too many active graph runs ({active}/{MAX_ACTIVE_RUNS}). Cancel one first."
                )
            run_id = uuid.uuid4().hex
            record = new_run_record(
                run_id=run_id,
                graph=norm,
                inputs=inputs if inputs is not None else [],
                scope=display_scope,
                reuse_cached=reuse_cached,
                up_to=up_to,
                retry_of=retry_of,
            )
            self._runs[run_id] = record
            self._run_order.append(run_id)
            self._prune_runs()

        thread = threading.Thread(
            target=self._run_worker,
            args=(record, flat, inputs if inputs is not None else [], session, reuse, scope, expansion.macro_children),
            name=f"studio-graph-{run_id[:8]}",
            daemon=True,
        )
        thread.start()
        return {"run_id": run_id, "status": "running", "nodes": dict(record["nodes"]), "up_to": up_to, "retry_of": retry_of}

    def retry_run(
        self,
        run_id: str,
        graph: dict[str, Any] | None = None,
        inputs: Any = None,
        *,
        reuse_cached: bool = False,
    ) -> dict[str, Any]:
        """Run a failed or cancelled run again from the node it stopped at.

        The nodes the run completed keep their outputs there (``graph`` defaults to the run's own graph,
        so an edited node simply runs again). ``retry_from`` names the first node that runs.
        """
        run_id = str(run_id)
        with self._lock:
            record = self._runs.get(run_id)
        base = self.compact_run(record) if record is not None else next(
            (run for run in self._history_runs() if run.get("id") == run_id), None,
        )
        if base is None:
            raise KeyError(run_id)
        if base["status"] not in TERMINAL_STATUSES:
            raise GraphRunConflictError("Wait for the active graph run to finish before retrying it.")
        if base["status"] == "completed":
            raise GraphRunConflictError("Only a failed or cancelled graph run can be retried.")
        target_graph = graph if graph is not None else base["graph"]
        target_inputs = inputs if inputs is not None else base.get("inputs") or []
        finished = {node_id for node_id, state in (base.get("nodes") or {}).items() if state in ("done", "reused")}
        resume_from = next(
            (node_id for node_id in topological_order(normalize_graph(target_graph)) if node_id not in finished),
            "",
        )
        started = self.start_run(
            target_graph,
            target_inputs,
            reuse_cached=reuse_cached,
            base=dict(base.get("node_outputs") or {}),
            retry_of=run_id,
        )
        return {**started, "retry_from": resume_from}

    def cache_report(self, graph: dict[str, Any]) -> dict[str, Any]:
        """Per node: its content hash, whether it randomizes and whether a run with reuse on would take
        its output from the cache instead of running it. Macro nodes aggregate their inner leaves."""
        from .cache import digest

        norm = normalize_graph(graph)
        exp = expand_graph(norm, self._model_defs() or None)
        flat = exp.graph
        topological_order(flat)
        try:
            session = self._session_provider() if callable(self._session_provider) else None
        except Exception:
            session = None
        fingerprints = content_hashes(
            flat, catalog=get_catalog(), model_defs=self._model_defs() or None, host=HostAdapter(session, self.plugin),
        )
        plan = reuse_plan(flat, fingerprints, self._cache_index())
        report: dict[str, dict[str, Any]] = {}
        for node in norm["nodes"]:
            node_id = str(node["id"])
            if node["type"] != "subgraph":
                if node_id in fingerprints:
                    report[node_id] = {
                        "hash": fingerprints[node_id].content_hash,
                        "cached": bool(node.get("enabled", True)) and plan.get(node_id, False),
                        "volatile": fingerprints[node_id].volatile,
                    }
                continue
            kids = [k for k in exp.macro_children.get(node_id, []) if k in fingerprints]
            report[node_id] = {
                "hash": digest([fingerprints[k].content_hash for k in kids]),
                "cached": bool(node.get("enabled", True)) and bool(kids) and all(plan.get(k, False) for k in kids),
                "volatile": any(fingerprints[k].volatile for k in kids),
            }
        return {"nodes": report}

    def _write_output_sidecar(self, path: str | Path, run_id: str, graph_name: str, graph: dict[str, Any]) -> None:
        try:
            write_output_sidecar(self.output_root, path, run_id, graph_name, graph)
        except Exception as exc:
            logger.warning("graph sidecar write failed for %s: %s", path, exc)

    def _run_worker(
        self,
        record: dict[str, Any],
        graph: dict[str, Any],
        runtime_inputs: Any,
        session: Any,
        reuse: OutputReuse | None,
        scope: set[str] | None,
        macro_children: dict[str, list[str]] | None = None,
    ) -> None:
        node_types = {node["id"]: node["type"] for node in graph.get("nodes") or []}
        node_models = {node["id"]: str((node.get("params") or {}).get("model_type") or "") for node in graph.get("nodes") or []}
        unload_flags = graph_unload_flags(record["graph"] if isinstance(record.get("graph"), dict) else graph)
        last_seen_model = {"type": ""}
        children_of = macro_children or {}
        owner_of = {cid: mid for mid, kids in children_of.items() for cid in kids}
        leaf_states: dict[str, str] = {}

        def macro_aggregate(mid: str) -> str:
            kids = children_of.get(mid) or []
            vals = [leaf_states.get(kid, record["nodes"].get(mid, "queued")) for kid in kids]
            if not vals:
                return record["nodes"].get(mid, "queued")
            if "error" in vals:
                return "error"
            if "cancelled" in vals:
                return "cancelled"
            if all(v == "skipped" for v in vals):
                return "skipped"
            if all(v in ("done", "reused", "skipped") for v in vals):
                if "reused" in vals and all(v in ("reused", "skipped") for v in vals):
                    return "reused"
                return "done"
            if any(v == "running" for v in vals):
                return "running"
            if all(v in ("done", "reused", "skipped", "queued") for v in vals) and any(v in ("done", "reused") for v in vals):
                return "running"
            return record["nodes"].get(mid, "queued")

        try:
            def on_progress(message: str, overall_pct: float) -> None:
                record["progress"] = max(0, min(100, int(round(overall_pct))))
                record["message"] = str(message or record["message"])
                record["phase"] = "running"
                self._emit(record, "progress", {"progress": record["progress"], "message": record["message"]})

            def on_node(node_id: str, state: str, result: Any) -> None:
                macro_id = owner_of.get(node_id)
                target_id = macro_id or node_id
                if macro_id:
                    leaf_states[node_id] = state
                    record["nodes"][macro_id] = macro_aggregate(macro_id)
                else:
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
                if state == "error":
                    record["failed_node"] = target_id
                file_name = ""
                if state in ("done", "reused", "error", "cancelled") and isinstance(result, dict):
                    for val in result.values():
                        if is_media_file(val):
                            if val not in record["outputs"]:
                                record["outputs"].append(val)
                                self._index_output(val)
                            if not file_name:
                                file_name = os.path.basename(val)
                                record["node_files"][target_id] = file_name
                emit_state = record["nodes"][target_id] if macro_id else state
                self._emit(record, "node", {
                    "node_id": target_id,
                    "state": emit_state,
                    "status": emit_state,
                    "progress": record["node_progress"].get(target_id, 100 if emit_state in ("done", "reused") else 0),
                    "file_name": file_name or record["node_files"].get(target_id, ""),
                })

            def on_output(node_id: str, entry: dict[str, Any]) -> None:
                entry["run_id"] = record["id"]
                record["node_outputs"][node_id] = entry
                record["node_hashes"][node_id] = entry["content_hash"]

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
                reuse=reuse,
                scope=scope,
                on_output=on_output,
            )
            # Merge any remaining media outputs.
            for path in list(execution.outputs or []):
                if path not in record["outputs"] and is_media_file(path):
                    record["outputs"].append(path)
                    self._index_output(path)
            record["variables"] = dict(execution.variables or {})
            record["node_hashes"] = dict(execution.node_hashes or {})
            record["reused"] = list(execution.reused or [])
            for out in record["outputs"]:
                self._write_output_sidecar(out, record["id"], str(record["graph_name"]), record["graph"])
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
                self._write_output_sidecar(out, record["id"], str(record["graph_name"]), record["graph"])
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
            return run_snapshot(record)

    def events_after(self, run_id: str, cursor: int) -> tuple[list[dict[str, Any]], int] | None:
        with self._lock:
            record = self._runs.get(str(run_id))
            if record is None:
                return None
            events = [event for event in record["events"] if event["id"] > cursor]
            return events, record["next_event"] - 1

    def compact_run(self, record: dict[str, Any]) -> dict[str, Any]:
        return compact_run(record)

    def run_record(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            record = self._runs.get(str(run_id))
            return self.compact_run(record) if record else None

    def all_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        """The most recent runs plus every active run that falls outside that window."""
        with self._lock:
            recent = self._run_order[-max(1, int(limit)):]
            recent_ids = set(recent)
            active_older = [
                run_id for run_id in self._run_order
                if run_id not in recent_ids
                and run_id in self._runs
                and self._runs[run_id].get("status") not in TERMINAL_STATUSES
            ]
            ids = recent + active_older
            return [
                self.compact_run(self._runs[rid])
                for rid in reversed(ids)
                if rid in self._runs
            ]

    def _prune_runs(self) -> None:
        prune_runs(self._runs, self._run_order)
