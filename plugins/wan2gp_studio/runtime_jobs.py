# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Bounded in-memory job records and atomic disk persistence for jobs & workflow runs."""
from __future__ import annotations

import copy
import json
import os
import threading
import time
from collections import deque
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any


def dedupe_messages(values: list[str]) -> list[str]:
    """Remove duplicate messages while keeping their original order."""
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


class JobRecord:
    """Small, bounded in-memory view of a WanGP SessionJob."""

    def __init__(self, job_id: str, model_type: str, prompt: str) -> None:
        self.id = job_id
        self.model_type = model_type
        self.prompt = prompt[:240]
        self.settings: dict[str, Any] | None = None
        self.status = "submitting"
        self.progress = 0
        self.phase = "queued"
        self.message = "Submitting to WanGP queue"
        self.created_at = time.time()
        self.updated_at = self.created_at
        self.generated_files: list[str] = []
        self.errors: list[str] = []
        self.session_job = None
        self.submit_failed = False
        self._lock = threading.RLock()
        self._events: deque[dict[str, Any]] = deque(maxlen=100)
        self._next_event_id = 1

    def emit(self, kind: str, data: Any = None) -> None:
        if isinstance(data, type) and is_dataclass(data):
            data = data.__name__
        elif is_dataclass(data):
            data = asdict(data)
        with self._lock:
            self._events.append({
                "id": self._next_event_id,
                "kind": kind,
                "data": data,
                "timestamp": time.time(),
            })
            self._next_event_id += 1
            self.updated_at = time.time()

    def update_progress(self, update: Any) -> None:
        progress = max(0, min(100, int(getattr(update, "progress", 0) or 0)))
        phase = str(getattr(update, "phase", "") or "running")
        status = str(getattr(update, "status", "") or phase)
        with self._lock:
            if self.status in {"completed", "failed", "cancelled"}:
                return
            self.progress = progress
            self.phase = phase
            self.message = status
            self.status = "running"
            self.updated_at = time.time()
        self.emit("progress", {
            "progress": progress,
            "phase": phase,
            "status": status,
            "current_step": getattr(update, "current_step", None),
            "total_steps": getattr(update, "total_steps", None),
            "task_index": getattr(update, "task_index", None),
            "task_count": getattr(update, "task_count", None),
        })

    def snapshot(self, *, include_settings: bool = True) -> dict[str, Any]:
        with self._lock:
            return {
                "id": self.id,
                "model_type": self.model_type,
                "prompt": self.prompt,
                "status": self.status,
                "progress": self.progress,
                "phase": self.phase,
                "message": self.message,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "generated_files": list(self.generated_files),
                "errors": list(self.errors),
                **({"settings": copy.deepcopy(self.settings)} if include_settings else {}),
            }

    def events_after(self, event_id: int) -> tuple[list[dict[str, Any]], int]:
        with self._lock:
            events = [event for event in self._events if event["id"] > event_id]
            latest = self._next_event_id - 1
        return events, latest


class StoredJob:
    """Read-only view of a job restored from on-disk history."""

    def __init__(self, snapshot: dict[str, Any]) -> None:
        self._snapshot = snapshot
        self.created_at = snapshot.get("created_at", 0)
        self.id = snapshot.get("id", "")

    def snapshot(self) -> dict[str, Any]:
        return self._snapshot


class StudioCallbacks:
    """Bridge WanGP SessionJob callbacks into a bounded JobRecord."""

    def __init__(self, record: JobRecord, monitor=None) -> None:
        self.record = record
        self.monitor = monitor

    def on_status(self, status: str) -> None:
        message = str(status or "").strip()
        if message:
            with self.record._lock:
                self.record.message = message
                self.record.updated_at = time.time()
            self.record.emit("status", {"message": message})

    def on_progress(self, update: Any) -> None:
        if self.monitor:
            self.monitor.start()
        self.record.update_progress(update)

    def on_preview(self, preview: Any) -> None:
        if (self.monitor and hasattr(self.monitor, "preview") and
                (getattr(preview, "image", None) is not None or getattr(preview, "video", None) is not None)):
            self.monitor.preview()
        # Never retain PIL images or MP4 preview bytes in backend memory.
        self.record.emit("preview", {
            "phase": str(getattr(preview, "phase", "") or ""),
            "progress": int(getattr(preview, "progress", 0) or 0),
            "has_image": getattr(preview, "image", None) is not None,
            "has_video": getattr(preview, "video", None) is not None,
        })

    def on_error(self, error: Any) -> None:
        message = str(getattr(error, "message", error) or "WanGP reported an error")
        with self.record._lock:
            self.record.errors.append(message)
            self.record.updated_at = time.time()
        self.record.emit("error", {"message": message})


def running_node_title(run: dict[str, Any]) -> str:
    """Return the display title of the currently executing node in a workflow run."""
    states = run.get("nodes") or {}
    if not isinstance(states, dict):
        return ""
    running = [node_id for node_id, state in states.items() if str(state) == "running"]
    if not running:
        return ""
    graph = run.get("graph") or {}
    titles = {
        node.get("id"): node.get("title") or node.get("type")
        for node in (graph.get("nodes") or [])
        if isinstance(node, dict)
    }
    return str(titles.get(running[0]) or "")


class StudioHistoryStore:
    """Atomic persistence for terminal jobs and workflow runs under ``<workspaces>/studio/``."""

    def __init__(self, plugin: Any, jobs: dict[str, JobRecord], jobs_lock: threading.Lock) -> None:
        self._plugin = plugin
        self._jobs = jobs
        self._jobs_lock = jobs_lock
        self.jobs_history_lock = threading.Lock()
        self.runs_history_lock = threading.Lock()

    def state_dir(self) -> Path:
        """History files live under ``<workspaces>/studio/`` so WorkspaceStore never sees them as manifests."""
        config = self._plugin.server_config if isinstance(getattr(self._plugin, "server_config", None), dict) else {}
        workspaces = config.get("workspaces_dir") or str(Path(__file__).resolve().parents[2] / "workspaces")
        return Path(workspaces) / "studio"

    def migrate_legacy_history(self, name: str) -> None:
        config = self._plugin.server_config if isinstance(getattr(self._plugin, "server_config", None), dict) else {}
        workspaces = config.get("workspaces_dir") or str(Path(__file__).resolve().parents[2] / "workspaces")
        legacy = Path(workspaces) / name
        if not legacy.is_file():
            return
        target_dir = self.state_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.replace(legacy, target_dir / name)
        except OSError:
            pass

    def jobs_history_path(self) -> Path:
        return self.state_dir() / "studio_jobs.json"

    def runs_history_path(self) -> Path:
        return self.state_dir() / "studio_runs.json"

    def finish_job(self, record: JobRecord, status: str, *, error: str | None = None) -> None:
        # Stage the terminal snapshot without exposing it to polling or SSE during disk I/O.
        with record._lock:
            record.session_job = None
            if error is not None:
                record.errors.append(error)
            final = record.snapshot()
        final.update(
            status=status, phase=status, updated_at=time.time(),
            message=error if error is not None else status.capitalize(),
        )
        if status == "completed":
            final["progress"] = 100
        with self.jobs_history_lock:
            try:
                with self._jobs_lock:
                    terminal = {"completed", "failed", "cancelled"}
                    records = [
                        job.snapshot() for job in self._jobs.values()
                        if job.snapshot(include_settings=False)["status"] in terminal
                    ]
                records.append(final)
                try:
                    disk = json.loads(self.jobs_history_path().read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    disk = []
                by_id = {item.get("id"): item for item in disk if isinstance(item, dict)}
                for item in records:
                    by_id[item["id"]] = item
                merged = sorted(by_id.values(), key=lambda item: item.get("created_at", 0), reverse=True)[:50]
                target = self.jobs_history_path()
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp_file = target.with_suffix(".tmp")
                tmp_file.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp_file, target)
            except Exception as exc:
                print(f"[Cockpit] job history persist failed: {exc}")
            # A disk error must not leave the generation permanently running.
            with record._lock:
                record.status = record.phase = status
                record.progress = final["progress"]
                record.message = final["message"]
                if error is None:
                    record.emit("complete", final)
                else:
                    record.emit("error", {"message": error})
                record.emit("closed", {"job_id": record.id})

    def persist_finished_run(self, record: dict[str, Any]) -> None:
        with self.runs_history_lock:
            try:
                try:
                    disk = json.loads(self.runs_history_path().read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    disk = []
                by_id = {item.get("id"): item for item in disk if isinstance(item, dict)}
                by_id[record["id"]] = record
                merged = sorted(by_id.values(), key=lambda item: item.get("created_at", 0), reverse=True)[:50]
                target = self.runs_history_path()
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp_file = target.with_suffix(".tmp")
                tmp_file.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp_file, target)
            except Exception as exc:
                print(f"[Cockpit] run history persist failed: {exc}")

    def _read_disk_json_unlocked(self, path: Path) -> list[dict[str, Any]]:
        try:
            disk = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [item for item in disk if isinstance(item, dict)] if isinstance(disk, list) else []

    def read_disk_jobs_unlocked(self) -> list[dict[str, Any]]:
        return self._read_disk_json_unlocked(self.jobs_history_path())

    def read_disk_jobs(self) -> list[dict[str, Any]]:
        with self.jobs_history_lock:
            return self.read_disk_jobs_unlocked()

    def read_disk_runs_unlocked(self) -> list[dict[str, Any]]:
        return self._read_disk_json_unlocked(self.runs_history_path())

    def read_disk_runs(self) -> list[dict[str, Any]]:
        with self.runs_history_lock:
            return self.read_disk_runs_unlocked()
