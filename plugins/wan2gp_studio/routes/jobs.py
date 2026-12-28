# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Unified task history (/api/tasks) and direct generation jobs (/api/jobs + SSE)."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import time
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..media_index import media_id_for
from ..runtime import StudioRuntime
from ..runtime_jobs import StoredJob, running_node_title


def register_job_routes(app: FastAPI, rt: StudioRuntime) -> None:
    @app.get("/api/tasks")
    def list_tasks(summary: bool = False):
        """Unified registry of direct generation jobs and native workflow runs."""
        tasks: list[dict[str, Any]] = []
        with rt.history.jobs_history_lock:
            with rt.jobs_lock:
                memory_jobs = {record.id: record.snapshot(include_settings=False) for record in rt.jobs.values()}
            disk_jobs = rt.history.read_disk_jobs_unlocked()
            seen: set[str] = set()
            for snapshot in list(memory_jobs.values()) + [
                item for item in disk_jobs if item.get("id") not in memory_jobs
            ]:
                seen.add(snapshot["id"])
                tasks.append({
                    "id": snapshot.get("id"),
                    "kind": "generation",
                    "status": snapshot.get("status") or "queued",
                    "name": snapshot.get("model_type") or "Generation",
                    "progress": snapshot.get("progress", 0),
                    "message": snapshot.get("message") or snapshot.get("prompt") or "",
                    "phase": snapshot.get("phase") or "",
                    "outputs": snapshot.get("generated_files") or [],
                    "errors": snapshot.get("errors") or [],
                    "created_at": snapshot.get("created_at", 0),
                })

        native_runs: dict[str, dict[str, Any]] = {}
        for item in rt.history.read_disk_runs():
            if item.get("id") and item.get("engine") == "studio-native":
                native_runs[item["id"]] = item
        for run in rt.graph_runner.all_runs(limit=50):
            if run.get("id"):
                native_runs[run["id"]] = run

        for run in native_runs.values():
            if run.get("id") in seen:
                continue
            seen.add(run.get("id"))
            tasks.append({
                "id": run.get("id"),
                "kind": "workflow",
                "engine": "studio-native",
                "status": run.get("status") or "running",
                "name": run.get("name") or "Workflow",
                "progress": run.get("progress", 0),
                "message": run.get("message") or "",
                "phase": run.get("phase") or running_node_title(run),
                "outputs": run.get("outputs") or [],
                "errors": run.get("errors") or [],
                "has_graph": bool(run.get("graph")),
                **({} if summary else {"graph": run.get("graph")}),
                "created_at": run.get("created_at", 0),
            })

        terminal = {"completed", "failed", "cancelled"}
        tasks.sort(key=lambda item: item.get("created_at", 0), reverse=True)
        active = [task for task in tasks if task["status"] not in terminal]
        history = [task for task in tasks if task["status"] in terminal][:50]
        visible = active + history
        for task in visible:
            task["media"] = [
                {"id": media_id_for(path), "name": os.path.basename(path)}
                for path in task["outputs"] if isinstance(path, str) and path
            ]
        return visible

    @app.get("/api/tasks/{task_id}/graph")
    def task_graph(task_id: str):
        return rt.run_with_graph(task_id)["graph"]

    @app.post("/api/tasks/{task_id}/repeat")
    def task_repeat(task_id: str):
        run = rt.run_with_graph(task_id)
        if run.get("status") not in {"completed", "failed", "cancelled"}:
            raise HTTPException(status_code=409, detail="Wait for the active workflow to finish before repeating it.")
        return rt.start_native_graph_run(run["graph"], run.get("inputs") or [])

    @app.get("/api/jobs")
    def list_jobs():
        with rt.history.jobs_history_lock:
            with rt.jobs_lock:
                records: list[Any] = list(rt.jobs.values())
                memory_ids = {record.id for record in records}
            for item in rt.history.read_disk_jobs_unlocked():
                if item.get("id") not in memory_ids:
                    records.append(StoredJob(item))
        records.sort(key=lambda item: item.created_at, reverse=True)
        snapshots = [record.snapshot() for record in records]
        terminal = {"completed", "failed", "cancelled"}
        active = [item for item in snapshots if item.get("status") not in terminal]
        history = [item for item in snapshots if item.get("status") in terminal][:50]
        return active + history

    @app.post("/api/jobs")
    async def submit_job(request: Request):
        payload = await request.json()
        settings = payload.get("settings") if isinstance(payload, dict) else None
        if not isinstance(settings, dict):
            raise HTTPException(status_code=400, detail="Request must contain a settings object.")
        return await rt.start_job(settings)

    @app.post("/api/jobs/{job_id}/repeat")
    async def repeat_job(job_id: str):
        with rt.jobs_lock:
            record = rt.jobs.get(str(job_id))
        stored_settings = None
        if record is None:
            for item in rt.history.read_disk_jobs():
                if item.get("id") == str(job_id):
                    stored_settings = item.get("settings")
                    break
            if not isinstance(stored_settings, dict):
                raise HTTPException(status_code=404, detail="Unknown job.")
        else:
            stored_settings = getattr(record, "settings", None)
        if not isinstance(stored_settings, dict):
            raise HTTPException(status_code=409, detail="This job has no stored settings to repeat.")
        return await rt.start_job(copy.deepcopy(stored_settings))

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str):
        with rt.jobs_lock:
            record = rt.jobs.get(job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Cockpit job not found.")
        with record._lock:
            session_job = record.session_job
        if session_job is None:
            raise HTTPException(status_code=409, detail="Job has not been admitted by WanGP yet.")
        try:
            session_job.cancel()
            record.emit("cancel_requested", {"job_id": job_id})
            return {"job_id": job_id, "status": "cancellation_requested"}
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not cancel job: {exc}") from exc

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str):
        with rt.jobs_lock:
            record = rt.jobs.get(job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Cockpit job not found.")
        return record.snapshot()

    @app.get("/api/jobs/{job_id}/events")
    async def job_events(job_id: str, request: Request):
        with rt.jobs_lock:
            record = rt.jobs.get(job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Cockpit job not found.")
        try:
            cursor = int(request.query_params.get("cursor") or request.headers.get("last-event-id") or 0)
        except ValueError:
            cursor = 0

        async def stream_events():
            position = max(0, cursor)
            last_heartbeat = time.monotonic()
            while True:
                snapshot = record.snapshot(include_settings=False)
                events, latest = record.events_after(position)
                for event in events:
                    position = event["id"]
                    yield f"id: {position}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
                if snapshot["status"] in {"completed", "failed", "cancelled"} and position >= latest:
                    yield "event: end\ndata: {}\n\n"
                    break
                if time.monotonic() - last_heartbeat >= 15:
                    yield ": keep-alive\n\n"
                    last_heartbeat = time.monotonic()
                await asyncio.sleep(0.35)

        return StreamingResponse(
            stream_events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
