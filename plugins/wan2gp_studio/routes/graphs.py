# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Native Studio IR graph routes (/api/graph/*)."""
from __future__ import annotations

import asyncio
import json
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from ..graph.comfy import DEFAULT_COMFY_REGISTRY, GraphImportError, export_comfyui_ui, import_payload
from ..graph.ir import (
    ALL_KNOWN_NODE_TYPES,
    CONFIG_NODE_TYPES,
    DEFERRED_NODE_REASONS,
    DEFERRED_NODE_TYPES,
    GENERATION_NODE_TYPES,
    INPUT_NODE_TYPES,
    SCHEMA as GRAPH_SCHEMA,
    V1_NODE_TYPES,
    _canonical_type,
    default_title,
    node_ports,
    validate_graph,
)
from ..graph.processors import get_catalog
from ..graph.store import _SAFE_SLUG_RE
from ..graph.subgraph import build_macro_node, expand_graph, normalize_interface
from ..graph.templates import build_templates
from ..runtime import StudioRuntime, graph_run_errors


def register_graph_routes(app: FastAPI, rt: StudioRuntime) -> None:
    @app.get("/api/graph/comfy-mappings")
    def graph_comfy_mappings():
        classes = DEFAULT_COMFY_REGISTRY.list_supported_classes()
        return {"count": len(classes), "classes": classes}

    @app.get("/api/graph/status")
    def graph_status():
        return {
            "state": "available",
            "engine": "studio-native",
            "schema": GRAPH_SCHEMA,
            "version": 1,
            "node_types_v1": sorted(V1_NODE_TYPES),
            "node_types_deferred": sorted(DEFERRED_NODE_TYPES),
        }

    @app.get("/api/graph/ports")
    def graph_node_ports(node_type: str, model_type: str | None = None):
        canonical = _canonical_type(node_type)
        if canonical not in ALL_KNOWN_NODE_TYPES:
            raise HTTPException(status_code=400, detail=f"Unknown node type '{node_type}'.")
        mt = str(model_type or "").strip()
        if canonical in DEFERRED_NODE_TYPES:
            return {
                "node_type": canonical,
                "model_type": mt,
                "available": False,
                "reason": DEFERRED_NODE_REASONS.get(canonical, "Deferred to a later release."),
                "ports": {},
            }
        defs = rt.graph_model_defs()
        ports = node_ports({"type": canonical, "params": {"model_type": mt} if mt else {}}, defs)
        return {
            "node_type": canonical,
            "model_type": mt,
            "available": True,
            "ports": ports,
        }

    @app.get("/api/graph/catalog")
    def graph_catalog():
        type_descriptions = []
        for ntype in sorted(V1_NODE_TYPES):
            sample_ports = node_ports({"type": ntype, "params": {}}, None)
            type_descriptions.append({
                "type": ntype,
                "title": default_title(ntype),
                "category": (
                    "input" if ntype in INPUT_NODE_TYPES
                    else "generation" if ntype in GENERATION_NODE_TYPES
                    else "config" if ntype in CONFIG_NODE_TYPES
                    else "text"
                ),
                "available": True,
                "ports": sample_ports,
            })
        for ntype in sorted(DEFERRED_NODE_TYPES):
            type_descriptions.append({
                "type": ntype,
                "title": default_title(ntype),
                "category": "deferred",
                "available": False,
                "deferred": True,
                "reason": DEFERRED_NODE_REASONS.get(ntype, "Deferred to a later release."),
                "ports": {},
            })
        return {
            "schema": GRAPH_SCHEMA,
            "version": 1,
            "node_types": type_descriptions,
            "models": rt.graph_models_for_catalog(),
            "blocks": rt.block_store.list(),
            "processors": get_catalog().as_dict(),
        }

    @app.get("/api/graph/processors")
    def graph_processors(refresh: bool = False):
        """WanGP's registered post-processors and control preprocessors; ``refresh`` bypasses the cache."""
        return get_catalog(refresh=refresh).as_dict()

    @app.get("/api/graph/workflows")
    def graph_workflows_list():
        return rt.graph_store.list()

    @app.get("/api/graph/workflows/{slug}")
    def graph_workflows_load(slug: str):
        try:
            record = rt.graph_store.load(slug)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if record is None:
            raise HTTPException(status_code=404, detail=f"Graph '{slug}' not found.")
        return record

    @app.post("/api/graph/workflows")
    async def graph_workflows_save(request: Request):
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        if not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
        name = payload.get("name") if isinstance(payload, dict) else None
        try:
            return rt.graph_store.save(graph, name=str(name) if name else None)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/api/graph/workflows/{slug}")
    async def graph_workflows_update(slug: str, request: Request):
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        if not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
        if not _SAFE_SLUG_RE.match(str(slug)):
            raise HTTPException(status_code=400, detail=f"Invalid slug '{slug}'.")
        try:
            return rt.graph_store.save(graph, name=payload.get("name"), slug=slug)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/graph/workflows/{slug}")
    def graph_workflows_delete(slug: str):
        try:
            ok = rt.graph_store.delete(slug)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not ok:
            raise HTTPException(status_code=404, detail=f"Graph '{slug}' not found.")
        return {"deleted": slug}

    @app.get("/api/graph/workflows/{slug}/export")
    def graph_workflows_export(slug: str, format: str = "studio"):
        try:
            record = rt.graph_store.load(slug)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if record is None:
            raise HTTPException(status_code=404, detail=f"Graph '{slug}' not found.")
        fmt = (format or "studio").strip().lower()
        data = (
            record["graph"]
            if fmt == "studio"
            else export_comfyui_ui(expand_graph(record["graph"], rt.graph_model_defs()).graph, rt.graph_model_defs())
            if fmt == "comfyui"
            else None
        )
        if data is None:
            raise HTTPException(status_code=400, detail="format must be 'studio' or 'comfyui'.")
        return Response(
            content=json.dumps(data, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{slug}.{fmt}.json"'},
        )

    @app.post("/api/graph/import")
    async def graph_import(request: Request):
        body = await request.json()
        if not isinstance(body, dict):
            raise HTTPException(status_code=422, detail={"message": "Import body must be a JSON object.", "report": {}})
        inner_graph = body.get("graph")
        use_inner = (
            isinstance(inner_graph, dict)
            and not any(k in body for k in ("nodes", "links", "prompt", "schema", "class_type"))
        )
        source = inner_graph if use_inner else body
        custom_name = str(body.get("name")) if body.get("name") else None
        try:
            graph, report = import_payload(source, name=custom_name, model_defs=rt.graph_model_defs())
        except GraphImportError as exc:
            raise HTTPException(status_code=422, detail={"message": str(exc), "report": exc.report}) from exc
        return {
            "graph": graph,
            "report": report,
            "name": graph.get("name"),
            "node_count": len(graph.get("nodes") or []),
        }

    @app.post("/api/graph/validate")
    async def graph_validate(request: Request):
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        if not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
        return validate_graph(graph, rt.graph_model_defs(), processor_catalog=get_catalog())

    @app.post("/api/graph/blocks")
    async def graph_blocks_save(request: Request):
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        if not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
        interface = payload.get("interface") if isinstance(payload.get("interface"), dict) else None
        if interface is not None:
            _, problems = normalize_interface(interface, graph, rt.graph_model_defs())
            if problems:
                raise HTTPException(status_code=400, detail="; ".join(problems))
        try:
            return rt.block_store.save(graph, payload.get("name"), interface=interface)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/graph/subgraphs/collapse")
    async def graph_subgraph_collapse(request: Request):
        """Build one macro node from selected nodes of ``graph`` (pure transform, nothing persisted)."""
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        selected = payload.get("selected_ids") if isinstance(payload, dict) else None
        if not isinstance(graph, dict) or not isinstance(selected, list):
            raise HTTPException(status_code=400, detail="Request body must include 'graph' and 'selected_ids' array.")
        try:
            macro = build_macro_node(
                str(payload.get("node_id") or "macro"),
                str(payload.get("name") or "Macro"),
                graph,
                {str(v) for v in selected},
                model_defs=rt.graph_model_defs() or None,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"node": macro}

    @app.post("/api/graph/subgraphs/expand")
    async def graph_subgraph_expand(request: Request):
        """Expand macro ``subgraph`` nodes into a flat Studio IR graph (pure transform)."""
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        if not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
        try:
            flat = expand_graph(graph, rt.graph_model_defs()).graph
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"graph": flat, "node_count": len(flat["nodes"]), "edge_count": len(flat["edges"])}

    @app.patch("/api/graph/blocks/{block_id}")
    async def graph_blocks_rename(block_id: str, request: Request):
        payload = await request.json()
        name = payload.get("name") if isinstance(payload, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise HTTPException(status_code=400, detail="Request body must include a non-empty 'name'.")
        try:
            block = rt.block_store.rename(block_id, name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if block is None:
            raise HTTPException(status_code=404, detail=f"Block '{block_id}' not found.")
        return block

    @app.delete("/api/graph/blocks/{block_id}")
    def graph_blocks_delete(block_id: str):
        try:
            ok = rt.block_store.delete(block_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not ok:
            raise HTTPException(status_code=404, detail=f"Block '{block_id}' not found.")
        return {"deleted": block_id}

    @app.get("/api/graph/templates")
    def graph_templates():
        """Starter templates with their models and processors bound to this installation."""
        return build_templates(
            rt.graph_models_for_catalog(),
            rt.graph_model_defs() or {},
            get_catalog().as_dict()["processes"],
        )

    @app.post("/api/graph/runs")
    async def graph_runs_start(request: Request):
        """Start a run. Body: ``{graph, inputs?, reuse_cached?, up_to?}`` — ``up_to`` names the node a
        partial run stops at, ``reuse_cached`` lets deterministic nodes take earlier outputs."""
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        if not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
        up_to = str(payload.get("up_to") or "").strip() or None
        return rt.start_native_graph_run(
            graph, payload.get("inputs"), reuse_cached=bool(payload.get("reuse_cached")), up_to=up_to,
        )

    @app.post("/api/graph/runs/{run_id}/retry")
    async def graph_runs_retry(run_id: str, request: Request):
        """Run a failed or cancelled run again from the node it stopped at, keeping the outputs of the
        nodes it completed. Body: ``{graph?, inputs?, reuse_cached?}``; ``graph`` defaults to the run's own."""
        raw = await request.body()
        try:
            payload = json.loads(raw) if raw else {}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Request body must be a JSON object.") from exc
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Request body must be a JSON object.")
        graph = payload.get("graph")
        if graph is not None and not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="'graph' must be an object.")
        return rt.retry_native_graph_run(
            run_id, graph, payload.get("inputs"), reuse_cached=bool(payload.get("reuse_cached")),
        )

    @app.post("/api/graph/cache/check")
    async def graph_cache_check(request: Request):
        """Per node of the graph: its content hash, whether it randomizes, and whether a run with
        "Reuse cached outputs" on would take its output from an earlier run instead of running it."""
        payload = await request.json()
        graph = payload.get("graph") if isinstance(payload, dict) else None
        if not isinstance(graph, dict):
            raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
        try:
            return rt.graph_runner.cache_report(graph)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/graph/runs/{run_id}")
    def graph_runs_snapshot(run_id: str):
        snapshot = rt.graph_runner.snapshot(run_id)
        if snapshot is None:
            raise HTTPException(status_code=404, detail="Graph run not found.")
        return snapshot

    @app.get("/api/graph/runs/{run_id}/events")
    async def graph_runs_events(run_id: str, request: Request):
        if rt.graph_runner.snapshot(run_id) is None:
            raise HTTPException(status_code=404, detail="Graph run not found.")
        try:
            cursor = int(request.query_params.get("cursor") or request.headers.get("last-event-id") or 0)
        except ValueError:
            cursor = 0

        async def stream():
            position = max(0, cursor)
            last_beat = time.monotonic()
            while True:
                bundle = rt.graph_runner.events_after(run_id, position)
                if bundle is None:
                    yield "event: end\ndata: {}\n\n"
                    return
                events, latest = bundle
                for event in events:
                    position = event["id"]
                    yield f"id: {position}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
                snapshot = rt.graph_runner.snapshot(run_id)
                if snapshot is None or (snapshot["status"] in {"completed", "failed", "cancelled"} and position >= latest):
                    yield "event: end\ndata: {}\n\n"
                    return
                if time.monotonic() - last_beat >= 15:
                    yield ": keep-alive\n\n"
                    last_beat = time.monotonic()
                await asyncio.sleep(0.35)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/api/graph/runs/{run_id}/cancel")
    def graph_runs_cancel(run_id: str):
        if not rt.graph_runner.cancel(run_id):
            raise HTTPException(status_code=404, detail="Graph run not found.")
        return {"run_id": run_id, "status": "cancellation_requested"}

    @app.post("/api/graph/runs/{run_id}/repeat")
    def graph_runs_repeat(run_id: str):
        with graph_run_errors():
            return rt.graph_runner.repeat_run(run_id)
