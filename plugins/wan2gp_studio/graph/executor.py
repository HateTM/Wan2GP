# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Execute Studio IR graphs through public WanGPSession methods with responsive cancel."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import media_ops
from .exec_support import (
    AUDIO_EXTS,
    IMAGE_EXTS,
    VIDEO_EXTS,
    GraphCancelled,
    GraphExecutionResult,
    HostAdapter,
    JobCallbacks,
    connected_values,
    execute_media_op,
    input_node_path,
    is_cancelled,
    run_preflight,
    select_file_for_kind,
    wait_session_job,
)
from .ir import (
    CONFIG_NODE_TYPES,
    GENERATION_NODE_TYPES,
    INPUT_NODE_TYPES,
    node_ports,
    normalize_graph,
    topological_order,
    validate_graph,
)
from .nodes import (
    build_task_settings,
    config_settings_for_node,
    substitute_variables,
)

__all__ = [
    "AUDIO_EXTS",
    "GraphCancelled",
    "GraphExecutionResult",
    "IMAGE_EXTS",
    "VIDEO_EXTS",
    "execute_graph",
    "media_ops",
    "run_preflight",
]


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

    host_adapter = HostAdapter(session, host)
    variables: dict[str, str] = {}
    values: dict[str, dict[str, Any]] = {}
    produced_paths_by_node: dict[str, list[str]] = {}
    all_produced: list[str] = []
    last_reported_pct = 0.0

    def report_progress(message: str, overall_pct: float) -> None:
        nonlocal last_reported_pct
        clamped = max(0.0, min(100.0, float(overall_pct)))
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
        if is_cancelled(cancel_check):
            raise GraphCancelled("Graph run cancelled.", partial_outputs=all_produced)
        if not node.get("enabled", True):
            values[node_id] = {}
            emit_node(node_id, "skipped", None)
            continue

        inputs = connected_values(edges, node_id, values)
        emit_node(node_id, "running", None)
        mark_node_progress(node_id, 0.0)
        out: dict[str, Any] = {}
        node_files: list[str] = []

        try:
            if ntype in INPUT_NODE_TYPES:
                path = input_node_path(node, runtime_inputs)
                for pname in (name for name, p in node_ports(node).items() if p.get("direction") == "out"):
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
                cbs = JobCallbacks(lambda pct: mark_node_progress(node_id, pct))
                job = session.submit_task(task_settings, callbacks=cbs)
                try:
                    result = wait_session_job(job, cancel_check, mark_node_progress)
                except InterruptedError:
                    raise GraphCancelled("Generation cancelled.", partial_outputs=all_produced)
                files = [str(f) for f in (getattr(result, "generated_files", None) or []) if f]
                ports = node_ports(node)
                for pname, pdef in ((name, p) for name, p in ports.items() if p.get("direction") == "out"):
                    chosen = select_file_for_kind(files, str(pdef.get("type") or "image")) or (files[0] if files else "")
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
                elif ptype == "voice_replacement":
                    job = session.submit_audio_remux(source, postprocess_audio=method, replace_voice_sample=params.get("replace_voice_sample"), return_media=True)
                elif ptype == "audio_edit":
                    job = session.submit_audio_postprocessing(source, postprocess_audio=method, return_media=True, **extra_params)
                else:
                    raise ValueError(f"Unsupported postprocess type '{ptype}' on node {node_id}.")
                try:
                    result = wait_session_job(job, cancel_check, lambda _pct: None)
                except InterruptedError:
                    raise GraphCancelled("Postprocess cancelled.", partial_outputs=all_produced)
                files = [str(f) for f in (getattr(result, "generated_files", None) or []) if f]
                chosen = select_file_for_kind(files, "media") or (files[0] if files else "")
                out = {"output": chosen}
                if chosen:
                    node_files.append(chosen)
            else:
                out, node_files = execute_media_op(ntype, node, inputs, root, cancel_check)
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

    consumed_sources = {(str(e["source"]["node"]), str(e["source"]["port"])) for e in edges}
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
