# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Support helpers for Studio IR graph execution: preflight, job waiting, adapters, and ffmpeg ops."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import media_ops
from .ir import INPUT_NODE_TYPES

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif"}
VIDEO_EXTS = {".mp4", ".webm", ".mkv", ".mov", ".avi"}
AUDIO_EXTS = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac"}


class GraphCancelled(InterruptedError):
    """Cancellation carrying outputs already produced before the interrupt."""

    def __init__(self, message: str = "Graph run cancelled.", partial_outputs: list[str] | None = None) -> None:
        super().__init__(message)
        self.partial_outputs = list(partial_outputs or [])


@dataclass
class GraphExecutionResult:
    outputs: list[str]
    variables: dict[str, str] = field(default_factory=dict)
    node_values: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Node id -> run-state record of the output it produced (``cache.make_output_entry``).
    node_outputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    node_hashes: dict[str, str] = field(default_factory=dict)
    #: Nodes whose output came from an earlier run instead of running.
    reused: list[str] = field(default_factory=list)
    #: The nodes the run was limited to, None for the whole graph.
    scope: set[str] | None = None


class JobCallbacks:
    """Public callback interface accepted by WanGPSession.submit_task."""

    def __init__(self, on_node_progress) -> None:
        self._on_node_progress = on_node_progress

    def on_progress(self, update: Any) -> None:
        pct = float(getattr(update, "progress", 0) or 0)
        self._on_node_progress(max(0.0, min(100.0, pct)))

    def on_status(self, status: str) -> None:
        return None

    def on_preview(self, preview: Any) -> None:
        return None

    def on_error(self, error: Any) -> None:
        return None


def is_cancelled(cancel_check) -> bool:
    return bool(cancel_check()) if callable(cancel_check) else False


def wait_session_job(job: Any, cancel_check, on_node_progress) -> Any:
    """Wait for a SessionJob using public attributes (.done, .cancel(), .result())."""
    cancel_started: float | None = None
    while not getattr(job, "done", False):
        if is_cancelled(cancel_check):
            if cancel_started is None:
                cancel_started = time.monotonic()
                cancel_fn = getattr(job, "cancel", None)
                if callable(cancel_fn):
                    try:
                        cancel_fn()
                    except Exception:
                        pass
            elif time.monotonic() - cancel_started > 30.0:
                raise InterruptedError("Timed out waiting for cancelled WanGP job to stop.")
        time.sleep(0.1)

    result = job.result()
    if is_cancelled(cancel_check) or getattr(result, "cancelled", False):
        raise InterruptedError("WanGP job cancelled.")
    if not getattr(result, "success", True):
        errors = list(getattr(result, "errors", None) or [])
        message = str(errors[0]) if errors else "WanGP job failed without an error message."
        raise RuntimeError(message)
    return result


def select_file_for_kind(files: list[str], kind: str) -> str:
    exts = IMAGE_EXTS if kind == "image" else VIDEO_EXTS if kind == "video" else AUDIO_EXTS if kind == "audio" else set()
    if exts:
        for f in files:
            if isinstance(f, str) and os.path.splitext(f)[1].lower() in exts:
                return f
    return next((str(f) for f in files if f), "")


def input_node_path(node: dict[str, Any], runtime_inputs: Any) -> str:
    params = node.get("params") if isinstance(node.get("params"), dict) else {}
    for key in ("path", "file", "image", "video", "audio", "media", "value"):
        val = params.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    slot = params.get("slot")
    if isinstance(runtime_inputs, dict):
        for key in (str(node.get("id")), str(slot) if slot is not None else ""):
            if key and key in runtime_inputs and runtime_inputs[key]:
                return str(runtime_inputs[key])
    if isinstance(runtime_inputs, (list, tuple)):
        try:
            idx = int(slot) if slot is not None else 0
        except (TypeError, ValueError):
            idx = 0
        if 0 <= idx < len(runtime_inputs) and runtime_inputs[idx]:
            return str(runtime_inputs[idx])
    return ""


def connected_values(edges: list[dict[str, Any]], target_node_id: str, values: dict[str, dict[str, Any]]) -> dict[str, list[Any]]:
    inputs: dict[str, list[Any]] = {}
    for edge in edges:
        tgt = edge.get("target") or {}
        src = edge.get("source") or {}
        if tgt.get("node") != target_node_id:
            continue
        src_node = src.get("node")
        src_port = src.get("port")
        src_values = values.get(src_node) or {}
        val = src_values.get(src_port)
        if val is None and len(src_values) == 1:
            val = next(iter(src_values.values()))
        if val is not None:
            inputs.setdefault(str(tgt.get("port") or ""), []).append(val)
    return inputs


class HostAdapter:
    """Adapter giving build_task_settings host methods backed by session / plugin."""

    def __init__(self, session: Any, host: Any = None) -> None:
        self._session = session
        self._host = host

    def get_default_settings(self, model_type: str) -> dict[str, Any]:
        for obj in (self._session, self._host):
            fn = getattr(obj, "get_default_settings", None)
            if callable(fn):
                try:
                    res = fn(model_type)
                    if isinstance(res, dict):
                        return res
                except Exception:
                    continue
        return {}

    def get_model_def(self, model_type: str) -> dict[str, Any] | None:
        for obj in (self._host, self._session):
            fn = getattr(obj, "get_model_def", None)
            if callable(fn):
                try:
                    res = fn(model_type)
                    if isinstance(res, dict):
                        return res
                except Exception:
                    continue
        return None

    def __getattr__(self, name: str) -> Any:
        for obj in (self._host, self._session):
            if obj is None:
                continue
            val = getattr(obj, name, None)
            if val is not None:
                return val
        raise AttributeError(name)


def run_preflight(
    graph: dict[str, Any],
    runtime_inputs: Any,
    model_defs: dict[str, dict[str, Any]] | None = None,
    node_ids: Any = None,
) -> list[str]:
    """Pre-start checks for input file paths that must exist before the first node starts.

    ``node_ids`` limits the check to the nodes a partial run executes.
    """
    problems: list[str] = []
    for node in graph.get("nodes") or []:
        if not node.get("enabled", True):
            continue
        if node_ids is not None and str(node["id"]) not in node_ids:
            continue
        ntype = node.get("type")
        if ntype in INPUT_NODE_TYPES:
            path = input_node_path(node, runtime_inputs)
            if not path:
                problems.append(f"Input node {node['id']} ({node.get('title')}) needs a file path (params.path or runtime_inputs).")
            elif not os.path.exists(path):
                problems.append(f"Input node {node['id']} references missing file: {path}")
        if ntype == "postprocess":
            media_params = node.get("params") or {}
            for key in ("media", "video_source", "audio_source"):
                val = media_params.get(key)
                if isinstance(val, str) and val.strip() and not os.path.exists(val):
                    problems.append(f"Postprocess node {node['id']} params.{key} file does not exist: {val}")
    return problems


def _first_input(inputs: dict[str, list[Any]], port: str, params: dict[str, Any], fallback_keys: tuple[str, ...] = ()) -> str:
    vals = [v for v in (inputs.get(port) or []) if v not in (None, "")]
    if vals:
        return str(vals[-1])
    for key in (port, *fallback_keys):
        val = params.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def execute_media_op(
    ntype: str,
    node: dict[str, Any],
    inputs: dict[str, list[Any]],
    root: Path,
    cancel_check,
    artifact_key: str | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Run one ffmpeg node. ``artifact_key`` (the node's content hash) goes into the output names, so the
    outputs of two runs never share a file unless they would have the same content."""
    params = node.get("params") or {}
    nid = node["id"]
    safe_id = "".join(ch for ch in nid if ch.isalnum() or ch in "-_") or "node"
    prefix = f"{safe_id}_{artifact_key}" if artifact_key else safe_id

    if ntype in ("last_frame", "extract_frame"):
        video = _first_input(inputs, "video", params, ("video_source",))
        if not video:
            raise ValueError(f"{node.get('title') or ntype} needs a video input.")
        out = root / f"{prefix}_frame.png"
        if ntype == "last_frame":
            path = media_ops.extract_last_frame(video, out, cancel_check)
        else:
            frame_no = int(params.get("frame") or params.get("frame_index") or 1)
            path = media_ops.extract_frame(video, frame_no, out, cancel_check)
        return {"image": path}, [path]

    if ntype == "video_probe":
        video = _first_input(inputs, "video", params, ("video_source",))
        if not video:
            raise ValueError("video_probe needs a video input.")
        import json as _json
        info = _json.dumps(media_ops.probe(video), ensure_ascii=False)
        return {"text": info, "metadata": info}, []

    if ntype == "image_sequence":
        images = [str(v) for v in (inputs.get("images") or []) if v]
        out = root / f"{prefix}_sequence.mp4"
        path = media_ops.concat(images, out, cancel_check) if len(images) > 1 else media_ops.trim(images[0], 0, 0, out, cancel_check)
        return {"video": path}, [path]

    if ntype == "ffmpeg_trim":
        video = _first_input(inputs, "video", params)
        out = root / f"{prefix}_trim.mp4"
        path = media_ops.trim(video, float(params.get("start") or 0), float(params.get("duration") or 0), out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_concat":
        videos: list[str] = []
        for item in inputs.get("videos") or []:
            if isinstance(item, list):
                videos.extend(str(x) for x in item if x)
            elif item:
                videos.append(str(item))
        if not videos and isinstance(params.get("videos"), list):
            videos = [str(v) for v in params["videos"]]
        out = root / f"{prefix}_concat.mp4"
        path = media_ops.concat(videos, out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_mux_audio":
        video = _first_input(inputs, "video", params)
        audio = _first_input(inputs, "audio", params)
        out = root / f"{prefix}_mux.mp4"
        path = media_ops.mux_audio(video, audio, out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_remove_audio":
        video = _first_input(inputs, "video", params)
        out = root / f"{prefix}_noaudio.mp4"
        path = media_ops.remove_audio(video, out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_resize":
        video = _first_input(inputs, "video", params)
        out = root / f"{prefix}_resize.mp4"
        path = media_ops.resize(video, int(params.get("width") or 1280), int(params.get("height") or 720), out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_fps":
        video = _first_input(inputs, "video", params)
        out = root / f"{prefix}_fps.mp4"
        path = media_ops.fps(video, float(params.get("fps") or 24), out, cancel_check)
        return {"output": path}, [path]

    raise ValueError(f"Unsupported node type '{ntype}' in native Studio graph executor.")
