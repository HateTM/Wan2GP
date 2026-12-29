# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Execute Studio IR graphs through public WanGPSession methods with responsive cancel."""
from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
from typing import Any

from ..submission import prepare_engine_task
from . import media_ops
from .cache import OutputReuse, content_hashes, input_signature, make_output_entry, restore_variables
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
    topological_order,
    validate_graph,
)
from .nodes import (
    build_task_settings,
    config_settings_for_node,
    substitute_variables,
)
from .processors import get_catalog, postprocess_source, resolve_postprocess, submit_postprocess
from .scope import induced_subgraph
from .subgraph import expand_graph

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
    processor_catalog: Any | None = None,
    reuse: OutputReuse | None = None,
    scope: set[str] | None = None,
    on_output: Any = None,
) -> GraphExecutionResult:
    """Execute graph v1. Returns GraphExecutionResult(outputs, variables, node_values, node_outputs, …).

    On cancellation raises GraphCancelled carrying partial outputs produced so far.
    ``processor_catalog`` validates ``postprocess`` nodes and builds their WanGP jobs; it defaults to
    WanGP's live processor catalog.

    ``reuse`` lets a node take the matching output of an earlier run instead of running (it is then
    reported with the state ``reused``). ``scope`` limits the run to the given nodes and what they depend
    on; the other nodes are reported with the state ``excluded``. ``on_output(node_id, entry)`` is called
    with the run-state record of every node that ran to completion.
    """
    catalog = processor_catalog if processor_catalog is not None else get_catalog()
    norm = expand_graph(graph, model_defs).graph
    executed = induced_subgraph(norm, scope) if scope is not None else norm
    validation = validate_graph(executed, model_defs, processor_catalog=catalog)
    if not validation["ok"]:
        raise ValueError("; ".join(validation["errors"]))

    order = topological_order(norm)
    problems = run_preflight(executed, runtime_inputs, model_defs)
    if problems:
        raise ValueError("Graph preflight failed: " + " | ".join(problems))

    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    node_by_id = {n["id"]: n for n in norm["nodes"]}
    edges = norm["edges"]

    def in_scope(node_id: str) -> bool:
        return scope is None or node_id in scope

    active_nodes = [nid for nid in order if node_by_id[nid].get("enabled", True) and in_scope(nid)]
    active_index = {nid: idx + 1 for idx, nid in enumerate(active_nodes)}
    active_total = max(1, len(active_nodes))

    host_adapter = HostAdapter(session, host)
    fingerprints = content_hashes(
        norm, catalog=catalog, model_defs=model_defs, host=host_adapter, runtime_inputs=runtime_inputs,
    )
    variables: dict[str, str] = {}
    values: dict[str, dict[str, Any]] = {}
    node_outputs: dict[str, dict[str, Any]] = {}
    reused: list[str] = []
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
        if not in_scope(node_id):
            values[node_id] = {}
            emit_node(node_id, "excluded", None)
            continue

        inputs = connected_values(edges, node_id, values)
        fingerprint = fingerprints[node_id]
        signature = input_signature(inputs)
        if reuse is not None:
            entry = reuse.find(node_id, fingerprint, signature)
            if entry is not None:
                entry = dict(entry)  # this run's record keeps its own copy, as a checkpoint of its own
                out = dict(entry["values"])
                restore_variables(variables, entry, node_id)
                values[node_id] = out
                files = [str(f) for f in (entry.get("files") or []) if f]
                if files:
                    produced_paths_by_node[node_id] = list(files)
                    all_produced.extend(files)
                node_outputs[node_id] = entry
                if callable(on_output):
                    on_output(node_id, entry)
                reused.append(node_id)
                emit_node(node_id, "reused", out)
                mark_node_progress(node_id, 100.0)
                continue

        emit_node(node_id, "running", None)
        mark_node_progress(node_id, 0.0)
        variables_before = dict(variables)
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
                try:
                    with ExitStack() as resources:
                        job = session.submit_task(
                            prepare_engine_task(task_settings, resources, model_def=model_def if isinstance(model_def, dict) else None),
                            callbacks=cbs,
                        )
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
                source = postprocess_source(params, inputs)
                if not source:
                    raise ValueError(f"{title} needs a source media file.")
                resolved, problems = resolve_postprocess(params, catalog, audio_connected=bool(inputs.get("audio")))
                if problems:
                    raise ValueError(f"{title}: " + "; ".join(problems))
                audio_files = [str(v) for v in (inputs.get("audio") or []) if v]
                reference_files = [str(v) for v in (inputs.get("references") or []) if v]
                job = submit_postprocess(
                    session,
                    resolved,
                    source=source,
                    audio=audio_files[-1] if audio_files else None,
                    references=reference_files,
                )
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
                out, node_files = execute_media_op(ntype, node, inputs, root, cancel_check, artifact_key=fingerprint.content_hash[:12])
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
        node_outputs[node_id] = make_output_entry(
            node_id=node_id,
            fingerprint=fingerprint,
            signature=signature,
            values=out,
            files=node_files,
            variables={key: value for key, value in variables.items() if key not in variables_before or variables_before[key] != value},
            run_id="",
        )
        if callable(on_output):
            on_output(node_id, node_outputs[node_id])
        emit_node(node_id, "done", out)
        mark_node_progress(node_id, 100.0)
        if release_unload_model is not None and callable(release_unload_model):
            release_unload_model(node, out)

    consumed_sources = {
        (str(e["source"]["node"]), str(e["source"]["port"])) for e in edges if in_scope(e["target"]["node"])
    }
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
    return GraphExecutionResult(
        outputs=final_outputs,
        variables=variables,
        node_values=values,
        node_outputs=node_outputs,
        node_hashes={nid: fingerprint.content_hash for nid, fingerprint in fingerprints.items()},
        reused=reused,
        scope=scope,
    )
