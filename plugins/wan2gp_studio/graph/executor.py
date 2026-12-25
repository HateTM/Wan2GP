"""Execute Studio IR graphs through public WanGPSession methods with responsive cancel."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ir import (
    CONFIG_NODE_TYPES,
    GENERATION_NODE_TYPES,
    INPUT_NODE_TYPES,
    node_ports,
    normalize_graph,
    topological_order,
    validate_graph,
)
from . import media_ops
from .nodes import (
    build_task_settings,
    config_settings_for_node,
    substitute_variables,
)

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


class _JobCallbacks:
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


def _is_cancelled(cancel_check) -> bool:
    return bool(cancel_check()) if callable(cancel_check) else False


def _wait_session_job(job: Any, cancel_check, on_node_progress) -> Any:
    """Wait for a SessionJob using public attributes (.done, .cancel(), .result())."""
    cancel_started: float | None = None
    while not getattr(job, "done", False):
        if _is_cancelled(cancel_check):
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
    if _is_cancelled(cancel_check) or getattr(result, "cancelled", False):
        raise InterruptedError("WanGP job cancelled.")
    if not getattr(result, "success", True):
        errors = list(getattr(result, "errors", None) or [])
        message = str(errors[0]) if errors else "WanGP job failed without an error message."
        raise RuntimeError(message)
    return result


def _select_file_for_kind(files: list[str], kind: str) -> str:
    exts = IMAGE_EXTS if kind == "image" else VIDEO_EXTS if kind == "video" else AUDIO_EXTS if kind == "audio" else set()
    if exts:
        for f in files:
            if isinstance(f, str) and os.path.splitext(f)[1].lower() in exts:
                return f
    return next((str(f) for f in files if f), "")


def _input_node_path(node: dict[str, Any], runtime_inputs: Any) -> str:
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


def _connected_values(edges: list[dict[str, Any]], target_node_id: str, values: dict[str, dict[str, Any]]) -> dict[str, list[Any]]:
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
        if val is None:
            # Fallback: if a single-output node is connected from a generic port name, pass its main output.
            if len(src_values) == 1:
                val = next(iter(src_values.values()))
        if val is not None:
            inputs.setdefault(str(tgt.get("port") or ""), []).append(val)
    return inputs


class _HostAdapter:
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
) -> list[str]:
    """Pre-start checks for input file paths that must exist before the first node starts.

    Files arriving through edges from upstream nodes are intentionally NOT checked here:
    upstream nodes have not produced them yet.
    """
    problems: list[str] = []
    for node in graph.get("nodes") or []:
        if not node.get("enabled", True):
            continue
        ntype = node.get("type")
        if ntype in INPUT_NODE_TYPES:
            path = _input_node_path(node, runtime_inputs)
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


def execute_graph(
    session: Any,
    graph: dict[str, Any],
    runtime_inputs: Any = None,
    *,
    output_root: str | Path,
    on_progress: Any = None,
    on_node: Any = None,
    cancel_check: Any = None,
    release_unload_model: Any = None,
    model_defs: dict[str, dict[str, Any]] | None = None,
    host: Any = None,
) -> GraphExecutionResult:
    """Execute graph v1. Returns GraphExecutionResult(outputs, variables, node_values).

    On cancellation raises GraphCancelled carrying partial outputs produced so far.
    """
    validation = validate_graph(graph, model_defs)
    if not validation["ok"]:
        raise ValueError("; ".join(validation["errors"]))

    norm = normalize_graph(graph)
    order = topological_order(norm)
    problems = run_preflight(norm, runtime_inputs, model_defs)
    if problems:
        raise ValueError("Graph preflight failed: " + " | ".join(problems))

    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    node_by_id = {n["id"]: n for n in norm["nodes"]}
    active_nodes = [nid for nid in order if node_by_id[nid].get("enabled", True)]
    active_index = {nid: idx + 1 for idx, nid in enumerate(active_nodes)}
    active_total = max(1, len(active_nodes))

    host_adapter = _HostAdapter(session, host)
    variables: dict[str, str] = {}
    values: dict[str, dict[str, Any]] = {}
    produced_paths_by_node: dict[str, list[str]] = {}
    all_produced: list[str] = []
    last_reported_pct = 0.0

    def report_progress(message: str, overall_pct: float) -> None:
        nonlocal last_reported_pct
        clamped = max(0.0, min(100.0, float(overall_pct)))
        # Keep global progress monotonic.
        if clamped < last_reported_pct:
            clamped = last_reported_pct
        last_reported_pct = clamped
        if callable(on_progress):
            on_progress(message, round(clamped, 2))

    def emit_node(node_id: str, state: str, result: Any = None) -> None:
        if callable(on_node):
            on_node(node_id, state, result)

    def mark_node_progress(node_id: str, node_pct: float) -> None:
        idx = active_index.get(node_id, 1)
        overall = ((idx - 1) + max(0.0, min(100.0, node_pct)) / 100.0) / active_total * 100.0
        report_progress(f"Node {node_by_id[node_id].get('title') or node_id}", overall)

    edges = norm["edges"]

    for node_id in order:
        node = node_by_id[node_id]
        ntype = node["type"]
        title = node.get("title") or ntype
        if _is_cancelled(cancel_check):
            raise GraphCancelled("Graph run cancelled.", partial_outputs=all_produced)
        if not node.get("enabled", True):
            values[node_id] = {}
            emit_node(node_id, "skipped", None)
            continue

        inputs = _connected_values(edges, node_id, values)
        emit_node(node_id, "running", None)
        mark_node_progress(node_id, 0.0)
        out: dict[str, Any] = {}
        node_files: list[str] = []

        try:
            if ntype in INPUT_NODE_TYPES:
                path = _input_node_path(node, runtime_inputs)
                out_ports = [name for name, p in node_ports(node).items() if p.get("direction") == "out"]
                for pname in out_ports:
                    out[pname] = path
            elif ntype in CONFIG_NODE_TYPES:
                cfg = config_settings_for_node(node)
                for pname, pdef in node_ports(node).items():
                    if pdef.get("direction") == "out":
                        out[pname] = cfg
            elif ntype == "text":
                params = node.get("params") or {}
                text_val = substitute_variables(params.get("text") or params.get("value") or params.get("prompt") or "", variables)
                out["text"] = text_val
                variables[f"{node_id}.text"] = text_val
                if params.get("variable_name"):
                    variables[str(params["variable_name"])] = text_val
            elif ntype == "prompt_enhancer":
                params = node.get("params") or {}
                prompt_vals = inputs.get("prompt") or []
                raw_prompt = str(prompt_vals[-1]) if prompt_vals else str(params.get("prompt") or "")
                prompt_text = substitute_variables(raw_prompt, variables).strip()
                if not prompt_text:
                    raise ValueError(f"{title} needs a prompt input.")
                enhancer_fn = getattr(host_adapter, "exec_prompt_enhancer_engine", None)
                if not callable(enhancer_fn):
                    raise RuntimeError("WanGP native prompt enhancer engine is not available in this runtime.")
                images = [str(v) for v in (inputs.get("images") or []) if v]
                answer = enhancer_fn(
                    getattr(session, "state", {}) or {},
                    str(params.get("target_model_type") or params.get("model_type") or ""),
                    None,
                    str(params.get("enhancer_mode") or params.get("prompt_enhancer") or "T"),
                    [prompt_text],
                    [None],
                    images or None,
                    bool(params.get("is_image", True)),
                    False,
                    int(params.get("seed") or -1),
                    None,
                    -1,
                    enhancer_kwargs={"image_prompt_type": "", "video_prompt_type": "", "audio_prompt_type": ""},
                )
                if isinstance(answer, (list, tuple)):
                    answer = answer[0] if answer else ""
                text_val = str(answer or "").strip()
                if not text_val:
                    raise RuntimeError("Prompt enhancer returned an empty prompt.")
                out["text"] = text_val
                variables[f"{node_id}.text"] = text_val
                if params.get("output_name"):
                    variables[str(params["output_name"])] = text_val
            elif ntype in GENERATION_NODE_TYPES:
                model_type = str((node.get("params") or {}).get("model_type") or "")
                model_def = host_adapter.get_model_def(model_type) if model_type else None
                task_settings = build_task_settings(
                    node,
                    inputs,
                    norm.get("graph_settings") or {},
                    host_adapter,
                    model_def=model_def if isinstance(model_def, dict) else None,
                    variables=variables,
                )
                cbs = _JobCallbacks(lambda pct: mark_node_progress(node_id, pct))
                job = session.submit_task(task_settings, callbacks=cbs)
                try:
                    result = _wait_session_job(job, cancel_check, mark_node_progress)
                except InterruptedError:
                    raise GraphCancelled("Generation cancelled.", partial_outputs=all_produced)
                files = [str(f) for f in (getattr(result, "generated_files", None) or []) if f]
                ports = node_ports(node)
                out_specs = [(name, p) for name, p in ports.items() if p.get("direction") == "out"]
                for pname, pdef in out_specs:
                    chosen = _select_file_for_kind(files, str(pdef.get("type") or "image"))
                    if not chosen and files:
                        chosen = files[0]
                    out[pname] = chosen
                    if chosen:
                        node_files.append(chosen)
                variables[f"{node_id}.output"] = str(out.get("output") or "")
                if (node.get("params") or {}).get("output_name") and out.get("output"):
                    variables[str(node["params"]["output_name"])] = str(out["output"])
            elif ntype == "postprocess":
                params = node.get("params") or {}
                media_vals = inputs.get("media") or []
                source = str(media_vals[-1]) if media_vals else str(params.get("media_source") or params.get("video_source") or params.get("audio_source") or "")
                if not source:
                    raise ValueError(f"{title} needs a source media file.")
                ptype = str(params.get("process_type") or "")
                method = str(params.get("method") or params.get("temporal_upsampling") or params.get("spatial_upsampling") or "")
                extra_params = {k: v for k, v in (params.get("parameters") or {}).items() if k != "multiplier"}
                if ptype == "temporal_upsampling":
                    job = session.submit_media_postprocessing(source, temporal_upsampling=method or "rife4", return_media=True, **extra_params)
                elif ptype == "spatial_upsampling":
                    job = session.submit_media_postprocessing(source, spatial_upsampling=method or "lanczos2", return_media=True, **extra_params)
                elif ptype == "soundtrack":
                    audio_vals = inputs.get("audio") or []
                    audio_src = str(audio_vals[-1]) if audio_vals else None
                    job = session.submit_audio_remux(source, postprocess_audio=method or "mmaudio", audio_source=audio_src, postprocess_audio_prompt=str(params.get("prompt") or ""), return_media=True)
                elif ptype in ("voice_replacement", "audio_edit"):
                    if ptype == "voice_replacement":
                        job = session.submit_audio_remux(source, postprocess_audio=method, replace_voice_sample=params.get("replace_voice_sample"), return_media=True)
                    else:
                        job = session.submit_audio_postprocessing(source, postprocess_audio=method, return_media=True, **extra_params)
                else:
                    raise ValueError(f"Unsupported postprocess type '{ptype}' on node {node_id}.")
                try:
                    result = _wait_session_job(job, cancel_check, lambda _pct: None)
                except InterruptedError:
                    raise GraphCancelled("Postprocess cancelled.", partial_outputs=all_produced)
                files = [str(f) for f in (getattr(result, "generated_files", None) or []) if f]
                chosen = _select_file_for_kind(files, "media") or (files[0] if files else "")
                out = {"output": chosen}
                if chosen:
                    node_files.append(chosen)
            else:
                # Pure ffmpeg / non-ML media operations.
                out, node_files = _execute_media_op(ntype, node, inputs, root, cancel_check)
        except GraphCancelled:
            emit_node(node_id, "cancelled", None)
            raise
        except InterruptedError:
            emit_node(node_id, "cancelled", None)
            raise GraphCancelled(f"{title} interrupted.", partial_outputs=all_produced)
        except Exception as exc:
            emit_node(node_id, "error", {"error": str(exc)})
            raise

        values[node_id] = out
        if node_files:
            produced_paths_by_node[node_id] = list(node_files)
            all_produced.extend(node_files)
        emit_node(node_id, "done", out)
        mark_node_progress(node_id, 100.0)
        if release_unload_model is not None and callable(release_unload_model):
            release_unload_model(node, out)

    # Terminal outputs: file outputs of nodes whose outgoing ports have no consumers.
    consumed_sources: set[tuple[str, str]] = set()
    for edge in edges:
        consumed_sources.add((str(edge["source"]["node"]), str(edge["source"]["port"])))
    final_outputs: list[str] = []
    for nid, files in produced_paths_by_node.items():
        ports = node_ports(node_by_id[nid])
        has_consumer = any((nid, pname) in consumed_sources for pname, p in ports.items() if p.get("direction") == "out")
        if not has_consumer:
            for f in files:
                if f and f not in final_outputs:
                    final_outputs.append(f)
    if not final_outputs and all_produced:
        final_outputs = list(dict.fromkeys(all_produced))

    report_progress("Complete", 100.0)
    return GraphExecutionResult(outputs=final_outputs, variables=variables, node_values=values)


def _first_input(inputs: dict[str, list[Any]], port: str, params: dict[str, Any], fallback_keys: tuple[str, ...] = ()) -> str:
    vals = [v for v in (inputs.get(port) or []) if v not in (None, "")]
    if vals:
        return str(vals[-1])
    for key in (port, *fallback_keys):
        val = params.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _execute_media_op(ntype: str, node: dict[str, Any], inputs: dict[str, list[Any]], root: Path, cancel_check) -> tuple[dict[str, Any], list[str]]:
    params = node.get("params") or {}
    nid = node["id"]
    safe_id = "".join(ch for ch in nid if ch.isalnum() or ch in "-_") or "node"

    if ntype in ("last_frame", "extract_frame"):
        video = _first_input(inputs, "video", params, ("video_source",))
        if not video:
            raise ValueError(f"{node.get('title') or ntype} needs a video input.")
        out = root / f"{safe_id}_frame.png"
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
        out = root / f"{safe_id}_sequence.mp4"
        path = media_ops.concat(images, out, cancel_check) if len(images) > 1 else media_ops.trim(images[0], 0, 0, out, cancel_check)
        return {"video": path}, [path]

    if ntype == "ffmpeg_trim":
        video = _first_input(inputs, "video", params)
        out = root / f"{safe_id}_trim.mp4"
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
        out = root / f"{safe_id}_concat.mp4"
        path = media_ops.concat(videos, out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_mux_audio":
        video = _first_input(inputs, "video", params)
        audio = _first_input(inputs, "audio", params)
        out = root / f"{safe_id}_mux.mp4"
        path = media_ops.mux_audio(video, audio, out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_remove_audio":
        video = _first_input(inputs, "video", params)
        out = root / f"{safe_id}_noaudio.mp4"
        path = media_ops.remove_audio(video, out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_resize":
        video = _first_input(inputs, "video", params)
        out = root / f"{safe_id}_resize.mp4"
        path = media_ops.resize(video, int(params.get("width") or 1280), int(params.get("height") or 720), out, cancel_check)
        return {"output": path}, [path]
    if ntype == "ffmpeg_fps":
        video = _first_input(inputs, "video", params)
        out = root / f"{safe_id}_fps.mp4"
        path = media_ops.fps(video, float(params.get("fps") or 24), out, cancel_check)
        return {"output": path}, [path]

    raise ValueError(f"Unsupported node type '{ntype}' in native Studio graph executor.")
