# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Tests for WF-004 reusable macro/subgraph nodes (graph/subgraph/, runner, BlockStore, routes)."""
from __future__ import annotations

import copy
import time
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from wan2gp_studio.graph.cache import OutputReuse, cache_index, content_hashes
from wan2gp_studio.graph.executor import execute_graph
from wan2gp_studio.graph.ir import SCHEMA, node_ports, normalize_graph, validate_graph
from wan2gp_studio.graph.runner import GraphRunner
from wan2gp_studio.graph.scope import variable_deps
from wan2gp_studio.graph.store import BlockStore, GraphStore
from wan2gp_studio.graph.subgraph import MAX_SUBGRAPH_DEPTH, build_macro_node, expand_graph
from wan2gp_studio.routes.graphs import register_graph_routes


def _node(node_id, node_type, **params):
    return {
        "id": node_id, "type": node_type, "title": node_type, "enabled": True,
        "position": {"x": 10, "y": 20}, "params": params,
    }


def _edge(source, source_port, target, target_port, eid=None):
    return {
        "id": eid or f"{source}.{source_port}->{target}.{target_port}",
        "source": {"node": source, "port": source_port},
        "target": {"node": target, "port": target_port},
    }


def _graph(*nodes, edges=()):
    return {"schema": SCHEMA, "version": 1, "name": "subgraph-test", "nodes": list(nodes), "edges": list(edges)}


def _sample_macro_setup():
    """t -> m1(e, gen) -> sink; macro has prompt input and image output."""
    g = _graph(
        _node("t", "text", text="a cat"),
        _node("e", "prompt_enhancer"),
        _node("gen", "generate_image", model_type="m", seed=7),
        _node("sink", "last_frame"),  # port mismatch if wired; use ffmpeg_trim for video? use postprocess-like via gen output
        edges=[_edge("t", "text", "e", "prompt")],
    )
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "sink"]
    g["nodes"].append(_node("gen2", "generate_image", model_type="m", seed=8))
    g["edges"] = [
        _edge("t", "text", "e", "prompt"),
        _edge("e", "text", "gen", "prompt"),
        _edge("gen", "output", "gen2", "image_start"),
    ]
    macro = build_macro_node("m1", "Enhance & Chain", g, {"e", "gen"})
    outer = _graph(
        g["nodes"][0],
        macro,
        _node("gen2", "generate_image", model_type="m", seed=8),
        edges=[_edge("t", "text", "m1", "prompt"), _edge("m1", "output", "gen2", "image_start")],
    )
    return g, macro, outer


class _FakeJob:
    def __init__(self, settings, image_path, fail=False):
        self.settings = settings
        self.done = False
        self._result = None
        self._image_path = image_path
        self._fail = fail
        self._thread = None
        import threading
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        time.sleep(0.02)
        self._result = SimpleNamespace(
            success=not self._fail, cancelled=False,
            errors=["synthetic failure"] if self._fail else [],
            generated_files=[] if self._fail else [self._image_path],
        )
        self.done = True

    def result(self, timeout=None):
        deadline = time.time() + (timeout or 5)
        while not self.done and time.time() < deadline:
            time.sleep(0.01)
        return self._result

    def cancel(self):
        self._fail = True
        self.done = True


class _FakeSession:
    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.tasks = []

    def get_default_settings(self, model_type):
        return {"model_type": model_type, "num_inference_steps": 4, "resolution": "512x512", "seed": 7}

    def submit_task(self, settings, callbacks=None):
        self.tasks.append(dict(settings))
        idx = len(self.tasks)
        path = self.tmp_path / f"img_{idx}.png"
        path.write_bytes(f"img-{idx}".encode())
        return _FakeJob(settings, str(path), fail=settings.get("prompt") == "FAIL")


# -- interface & macro construction -------------------------------------------------------------

def test_build_macro_node_derives_typed_boundary_interface():
    _, macro, _ = _sample_macro_setup()
    assert macro["type"] == "subgraph"
    sub = macro["params"]["subgraph"]
    inputs = {p["name"]: p for p in sub["interface"]["inputs"]}
    # Boundary into selection is t.text -> e.prompt; boundary out of selection is gen.output -> gen2.image_start
    assert list(inputs) == ["prompt"]
    assert inputs["prompt"]["targets"] == [{"node": "e", "port": "prompt"}]
    outputs = {p["name"]: p for p in sub["interface"]["outputs"]}
    assert list(outputs) == ["output"] and outputs["output"]["source"] == {"node": "gen", "port": "output"}


def test_build_macro_node_exposes_output_boundary_port():
    g = _graph(
        _node("t", "text", text="cat"),
        _node("gen", "generate_image", model_type="m", seed=3),
        _node("out", "postprocess", process_type="spatial_upsampling", method="lanczos"),
        edges=[_edge("t", "text", "gen", "prompt"), _edge("gen", "output", "out", "media")],
    )
    macro = build_macro_node("m", "Macro", g, {"gen"}, model_defs=None)
    ports = node_ports(macro)
    assert set(ports) == {"prompt", "output"}
    assert ports["prompt"]["type"] == "prompt" and ports["prompt"]["direction"] == "in"
    assert ports["output"]["type"] == "image" and ports["output"]["direction"] == "out"


def test_build_macro_node_requires_selection():
    with pytest.raises(ValueError, match="Select at least one node"):
        build_macro_node("m", "Empty", _graph(_node("t", "text")), set())


def test_macro_survives_normalize_and_graph_store(tmp_path):
    _, _, outer = _sample_macro_setup()
    store = GraphStore(tmp_path / "graphs")
    saved = store.save(outer)
    loaded = store.load(saved["slug"])
    macro_node = next(n for n in loaded["graph"]["nodes"] if n["type"] == "subgraph")
    assert macro_node["params"]["subgraph"]["interface"]["inputs"][0]["name"] == "prompt"
    assert {n["id"] for n in macro_node["params"]["subgraph"]["graph"]["nodes"]} == {"e", "gen"}


# -- expansion -----------------------------------------------------------------------------------

def test_expand_graph_flattens_and_rewires_boundary_edges_deterministically():
    _, _, outer = _sample_macro_setup()
    exp1 = expand_graph(outer)
    exp2 = expand_graph(outer)
    assert exp1.graph["nodes"] == exp2.graph["nodes"] and exp1.graph["edges"] == exp2.graph["edges"]
    flat_ids = {n["id"] for n in exp1.graph["nodes"]}
    assert flat_ids == {"t", "m1/e", "m1/gen", "gen2"}
    edges = {(e["source"]["node"], e["source"]["port"], e["target"]["node"], e["target"]["port"]) for e in exp1.graph["edges"]}
    assert ("t", "text", "m1/e", "prompt") in edges
    assert ("m1/e", "text", "m1/gen", "prompt") in edges
    assert ("m1/gen", "output", "gen2", "image_start") in edges  # fan-out from inner output to outer node? none -> inner pair
    # expansion is idempotent (ignoring fresh top-level graph id from normalize_graph)
    again = expand_graph(exp1.graph).graph
    assert again["nodes"] == exp1.graph["nodes"] and again["edges"] == exp1.graph["edges"]


def test_expand_nested_macro_and_fanout_input():
    inner_leaf = _graph(
        _node("g1", "generate_image", model_type="m", prompt="one", seed=5),
        _node("g2", "generate_image", model_type="m", prompt="two", seed=6),
    )
    inner_macro_node = {
        "id": "inner", "type": "subgraph", "title": "Inner", "enabled": True, "position": {"x": 0, "y": 0},
        "params": {"subgraph": {"interface": {
            "inputs": [{"name": "style", "type": "text", "targets": [
                {"node": "g1", "port": "prompt"}, {"node": "g2", "port": "prompt"},
            ]}],
            "outputs": [{"name": "first", "type": "image", "source": {"node": "g1", "port": "output"}}],
        }, "graph": inner_leaf}},
    }
    outer_macro_node = {
        "id": "wrap", "type": "subgraph", "title": "Wrap", "enabled": True, "position": {"x": 0, "y": 0},
        "params": {"subgraph": {"interface": {
            "inputs": [{"name": "style", "type": "text", "targets": [{"node": "inner", "port": "style"}]}],
            "outputs": [{"name": "first", "type": "image", "source": {"node": "inner", "port": "first"}}],
        }, "graph": _graph(inner_macro_node)}},
    }
    outer = _graph(
        _node("t", "text", text="styled"),
        outer_macro_node,
        _node("dst", "generate_image", model_type="m", seed=1),
        edges=[_edge("t", "text", "wrap", "style"), _edge("wrap", "first", "dst", "image_start")],
    )
    flat = expand_graph(outer).graph
    edges = {(e["source"]["node"], e["source"]["port"], e["target"]["node"], e["target"]["port"]) for e in flat["edges"]}
    assert ("t", "text", "wrap/inner/g1", "prompt") in edges
    assert ("t", "text", "wrap/inner/g2", "prompt") in edges
    assert ("wrap/inner/g1", "output", "dst", "image_start") in edges
    assert validate_graph(outer)["ok"]


def test_overrides_and_disabled_macro_do_not_mutate_stored_subgraph():
    macro = build_macro_node("m", "M", _graph(_node("g", "generate_image", model_type="m", prompt="orig", seed=3)), {"g"})
    macro["params"]["overrides"] = {"g.prompt": "patched"}
    macro["enabled"] = False
    snapshot = copy.deepcopy(macro)
    flat = expand_graph(_graph(macro)).graph
    leaf = flat["nodes"][0]
    assert leaf["params"]["prompt"] == "patched" and leaf["enabled"] is False
    assert macro == snapshot


def test_variable_placeholder_dependencies_rewritten_for_inner_ids():
    inner = _graph(
        _node("a", "text", text="base"),
        _node("b", "generate_image", model_type="m", prompt="{{a.text}} style", seed=4),
    )
    macro = build_macro_node("m", "M", inner, {"a", "b"})
    flat = expand_graph(_graph(macro)).graph
    b_node = next(n for n in flat["nodes"] if n["id"] == "m/b")
    assert "m/a.text" in str(b_node["params"])
    deps = variable_deps(flat["nodes"], flat["edges"])
    assert any(producer == "m/a" for _, producer in deps["m/b"])


def test_expansion_rejects_excess_depth_and_invalid_interface():
    leaf = _node("g", "generate_image", model_type="m", seed=1)
    node = leaf
    for depth in range(MAX_SUBGRAPH_DEPTH + 2):
        inner = _graph(node) if isinstance(node, dict) else node
        node = {
            "id": f"m{depth}", "type": "subgraph", "enabled": True, "title": "m", "params": {
                "subgraph": {"interface": {"inputs": [], "outputs": []}, "graph": inner},
            },
        }
    with pytest.raises(ValueError, match="maximum nesting depth"):
        expand_graph(_graph(node))

    bad = {
        "id": "bad", "type": "subgraph", "title": "Bad",
        "params": {"subgraph": {"interface": {"inputs": [{"name": "x", "targets": [{"node": "ghost", "port": "prompt"}]}], "outputs": []}, "graph": _graph(leaf)}},
    }
    v = validate_graph(_graph(bad))
    assert not v["ok"] and any("ghost" in err for err in v["errors"])


# -- validation ----------------------------------------------------------------------------------

def test_validate_graph_checks_macro_ports_and_boundary_compatibility():
    _, macro, outer = _sample_macro_setup()
    assert validate_graph(outer)["ok"]
    bad_port = copy.deepcopy(outer)
    bad_port["edges"][0]["target"]["port"] = "nonexistent"
    assert not validate_graph(bad_port)["ok"]
    bad_type = _graph(_node("img", "input_image", path="x.png"), macro, edges=[_edge("img", "image", "m1", "prompt")])
    v = validate_graph(bad_type)
    assert not v["ok"] and any("incompatible ports" in e for e in v["errors"])


def test_validate_graph_detects_cycle_through_macro():
    inner = _graph(_node("pe", "prompt_enhancer"))
    macro = {
        "id": "m", "type": "subgraph", "title": "M", "enabled": True, "position": {"x": 0, "y": 0},
        "params": {"subgraph": {"interface": {
            "inputs": [{"name": "prompt", "type": "prompt", "targets": [{"node": "pe", "port": "prompt"}]}],
            "outputs": [{"name": "text", "type": "text", "source": {"node": "pe", "port": "text"}}],
        }, "graph": inner}},
    }
    graph = _graph(
        macro,
        _node("pe2", "prompt_enhancer"),
        edges=[_edge("m", "text", "pe2", "prompt"), _edge("pe2", "text", "m", "prompt")],
    )
    v = validate_graph(graph)
    assert not v["ok"] and any("cycle" in err.lower() for err in v["errors"])


# -- cache & execution ---------------------------------------------------------------------------

def test_inner_node_hash_matches_standalone_hash_for_cross_macro_cache_reuse(tmp_path):
    t = _node("t", "text", text="hello")
    g = _node("g", "generate_image", model_type="m", seed=11)
    standalone = _graph(t, g, edges=[_edge("t", "text", "g", "prompt")])
    macro = build_macro_node("m", "M", standalone, {"g"})
    wrapped = _graph(t, macro, edges=[_edge("t", "text", "m", "prompt")])
    flat_inner = expand_graph(wrapped).graph
    # Compare hash of the standalone leaf vs the expanded inner leaf (relabel standalone node to expanded id? hash ignores node id)
    h_standalone = content_hashes(standalone)["g"].content_hash
    h_expanded = content_hashes(flat_inner)["m/g"].content_hash
    assert h_standalone == h_expanded

    session = _FakeSession(tmp_path)
    run1 = execute_graph(session, standalone, output_root=tmp_path / "out")
    session.tasks.clear()
    reuse = OutputReuse(cache_index([{"created_at": time.time(), "node_outputs": run1.node_outputs}]))
    macro_run = execute_graph(session, wrapped, output_root=tmp_path / "out", reuse=reuse)
    assert "m/g" in macro_run.reused
    assert session.tasks == []  # inner node served from the standalone run's cache


def test_execute_graph_runs_macro_inner_nodes(tmp_path):
    _, macro, _ = _sample_macro_setup()
    # Macro = text node + generate_image inside; wire outer text into macro
    inner = _graph(
        _node("t_in", "text", text="inner default"),
        _node("g", "generate_image", model_type="m", seed=7),
        edges=[_edge("t_in", "text", "g", "prompt")],
    )
    macro2 = {
        "id": "mm", "type": "subgraph", "title": "GenMacro", "enabled": True, "position": {"x": 0, "y": 0},
        "params": {"subgraph": {"interface": {
            "inputs": [{"name": "prompt", "type": "prompt", "targets": [{"node": "g", "port": "prompt"}]}],
            "outputs": [{"name": "image", "type": "image", "source": {"node": "g", "port": "output"}}],
        }, "graph": inner}},
    }
    graph = _graph(
        _node("outside", "text", text="outside prompt"),
        macro2,
        _node("after", "generate_image", model_type="m", seed=9),
        edges=[_edge("outside", "text", "mm", "prompt"), _edge("mm", "image", "after", "image_start")],
    )
    session = _FakeSession(tmp_path)
    res = execute_graph(session, graph, output_root=tmp_path / "out", processor_catalog=_dummy_catalog())
    assert len(session.tasks) == 2
    assert session.tasks[0]["prompt"] == "outside prompt"
    assert res.outputs  # final unconsumed output file produced


def _dummy_catalog():
    from wan2gp_studio.graph.processors import ProcessorCatalog
    return ProcessorCatalog.from_dict({"processes": [], "preprocessors": []})


def test_runner_reports_top_level_macro_statuses_up_to_and_retry(tmp_path, monkeypatch):
    from wan2gp_studio.graph import processors

    cat = _dummy_catalog()
    monkeypatch.setattr(processors, "get_catalog", lambda refresh=False: cat)
    monkeypatch.setattr("wan2gp_studio.graph.runner.get_catalog", lambda refresh=False: cat)
    monkeypatch.setattr("wan2gp_studio.graph.executor.get_catalog", lambda: cat)

    inner = _graph(
        _node("t", "text", text="first"),
        _node("g1", "generate_image", model_type="m", seed=1),
        _node("g2", "generate_image", model_type="m", seed=2),
        edges=[_edge("t", "text", "g1", "prompt"), _edge("g1", "output", "g2", "image_start")],
    )
    macro = {
        "id": "m", "type": "subgraph", "title": "Chain", "enabled": True, "position": {"x": 0, "y": 0},
        "params": {"subgraph": {"interface": {"inputs": [], "outputs": [{"name": "out", "type": "image", "source": {"node": "g2", "port": "output"}}]}, "graph": inner}},
    }
    graph = _graph(
        macro,
        _node("tail", "generate_image", model_type="m", seed=3),
        edges=[_edge("m", "out", "tail", "image_start")],
    )
    session = _FakeSession(tmp_path)
    runner = GraphRunner(_FakePlugin(), output_root=tmp_path / "out", session_provider=lambda: session)

    # 1) Run up to macro -> macro runs inner nodes, tail is excluded and only top-level ids reported
    started = runner.start_run(graph, up_to="m")
    snap = _wait_done(runner, started["run_id"])
    assert snap["status"] == "completed"
    assert set(snap["nodes"]) == {"m", "tail"}
    assert snap["nodes"] == {"m": "done", "tail": "excluded"}
    assert len(session.tasks) == 2  # only g1, g2 inside macro ran
    assert snap["graph"]["nodes"][0]["type"] == "subgraph"

    # 2) Fail an inner node -> macro reports error and failed_node points at macro card
    fail_graph = copy.deepcopy(graph)
    # g2 has no prompt edge (only image_start), so params.prompt="FAIL" makes g2 fail after g1 completed
    fail_graph["nodes"][0]["params"]["subgraph"]["graph"]["nodes"][2]["params"]["prompt"] = "FAIL"
    started2 = runner.start_run(fail_graph)
    snap2 = _wait_done(runner, started2["run_id"])
    assert snap2["status"] == "failed" and snap2["nodes"]["m"] == "error" and snap2["failed_node"] == "m"
    assert set(snap2["nodes"]) == {"m", "tail"}

    # 3) Retry keeps completed inner node g1 from base cache and re-runs only failing g2
    before = len(session.tasks)
    retry_started = runner.retry_run(snap2["id"], graph=fail_graph)
    snap3 = _wait_done(runner, retry_started["run_id"])
    assert snap3["status"] == "failed"
    assert len(session.tasks) == before + 1
    assert "m/g1" in snap3["node_outputs"]
    assert snap3["node_outputs"]["m/g1"]["content_hash"] == snap2["node_outputs"]["m/g1"]["content_hash"]
    assert snap3["node_outputs"]["m/g1"]["run_id"] == snap3["id"]


class _FakePlugin:
    def __init__(self):
        self.releases = 0

    def release_model(self):
        self.releases += 1


def _wait_done(runner, run_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        snap = runner.snapshot(run_id)
        if snap and snap["status"] in ("completed", "failed", "cancelled"):
            return snap
        time.sleep(0.03)
    raise AssertionError("Run did not finish in time")


def test_runner_disabled_macro_reports_skipped(tmp_path, monkeypatch):
    from wan2gp_studio.graph import processors

    cat = _dummy_catalog()
    monkeypatch.setattr("wan2gp_studio.graph.runner.get_catalog", lambda refresh=False: cat)
    monkeypatch.setattr("wan2gp_studio.graph.executor.get_catalog", lambda: cat)
    macro = build_macro_node("m", "M", _graph(_node("g", "generate_image", model_type="m", seed=3)), {"g"})
    macro["enabled"] = False
    graph = _graph(macro)
    session = _FakeSession(tmp_path)
    runner = GraphRunner(_FakePlugin(), output_root=tmp_path / "out", session_provider=lambda: session)
    started = runner.start_run(graph)
    snap = _wait_done(runner, started["run_id"])
    assert snap["status"] == "completed" and snap["nodes"] == {"m": "skipped"}
    assert session.tasks == []


def test_cache_report_aggregates_macro_cache_state(tmp_path):
    t = _node("t", "text", text="cached")
    g = _node("g", "generate_image", model_type="m", seed=11)
    macro = build_macro_node("m", "M", _graph(t, g, edges=[_edge("t", "text", "g", "prompt")]), {"t", "g"})
    graph = _graph(macro)
    session = _FakeSession(tmp_path)
    run = execute_graph(session, graph, output_root=tmp_path / "out")

    class _R(GraphRunner):
        def _history_runs(self):
            return [{"created_at": time.time(), "node_outputs": run.node_outputs}]

    runner = _R(_FakePlugin(), output_root=tmp_path / "out", session_provider=lambda: session)
    report = runner.cache_report(graph)
    assert set(report["nodes"]) == {"m"}
    assert report["nodes"]["m"]["cached"] is True and report["nodes"]["m"]["volatile"] is False


# -- BlockStore & API ----------------------------------------------------------------------------

def test_block_store_macro_recipe_roundtrip_and_legacy_blocks(tmp_path):
    g = _graph(_node("t", "text", text="x"), _node("gen", "generate_image", model_type="m"))
    _, _, outer = _sample_macro_setup()
    macro = next(n for n in outer["nodes"] if n["type"] == "subgraph")
    sub = macro["params"]["subgraph"]
    store = BlockStore(tmp_path / "blocks")
    b = store.save(sub["graph"], "Recipe A", interface=sub["interface"])
    loaded = store.load(b["id"])
    assert loaded["kind"] == "macro" and loaded["interface"] == sub["interface"]
    legacy = store.save(g, "Legacy")
    assert "kind" not in legacy and store.load(legacy["id"])["graph"]["nodes"]
    renamed = store.rename(b["id"], "Recipe renamed")
    assert renamed["id"] == b["id"] and renamed["name"] == "Recipe renamed"
    assert renamed["kind"] == "macro" and renamed["graph"]["name"] == "Recipe renamed"
    assert store.load(b["id"])["interface"] == sub["interface"]
    with pytest.raises(ValueError):
        store.rename(b["id"], "   ")


def test_subgraph_routes_and_macro_block_api(tmp_path):
    app = FastAPI()
    inner = _graph(
        _node("t", "text", text="hi"),
        _node("g", "generate_image", model_type="m", seed=4),
        edges=[_edge("t", "text", "g", "prompt")],
    )
    macro = build_macro_node("m", "Chain", inner, {"g"})
    sub = macro["params"]["subgraph"]
    graph = _graph(_node("outside", "text", text="outside"), macro, edges=[_edge("outside", "text", "m", "prompt")])
    rt = SimpleNamespace(
        block_store=BlockStore(tmp_path / "blocks"),
        graph_store=GraphStore(tmp_path / "graphs"),
        graph_model_defs=lambda: {"m": {}},
        graph_models_for_catalog=lambda: [],
    )
    register_graph_routes(app, rt)
    client = TestClient(app)

    c = client.post("/api/graph/subgraphs/collapse", json={"graph": inner, "selected_ids": ["t", "g"], "name": "Chain"})
    assert c.status_code == 200 and c.json()["node"]["type"] == "subgraph"
    ex = client.post("/api/graph/subgraphs/expand", json={"graph": graph})
    assert ex.status_code == 200 and ex.json()["node_count"] == 2
    v = client.post("/api/graph/validate", json={"graph": graph})
    assert v.status_code == 200 and v.json()["ok"] is True

    b = client.post("/api/graph/blocks", json={"graph": sub["graph"], "interface": sub["interface"], "name": "R1"})
    assert b.status_code == 200 and b.json()["kind"] == "macro"
    block_id = b.json()["id"]
    renamed = client.patch(f"/api/graph/blocks/{block_id}", json={"name": "R1 renamed"})
    assert renamed.status_code == 200 and renamed.json()["name"] == "R1 renamed"
    assert renamed.json()["interface"] == sub["interface"]
    assert client.patch(f"/api/graph/blocks/{block_id}", json={"name": " "}).status_code == 400
    assert client.patch("/api/graph/blocks/missing-block", json={"name": "Nope"}).status_code == 404
    bad = client.post("/api/graph/blocks", json={
        "graph": sub["graph"], "name": "Bad",
        "interface": {"inputs": [{"name": "p", "targets": [{"node": "missing", "port": "prompt"}]}], "outputs": []},
    })
    assert bad.status_code == 400

    saved = rt.graph_store.save(graph, "Macro WF")
    comfy = client.get(f"/api/graph/workflows/{saved['slug']}/export?format=comfyui")
    assert comfy.status_code == 200  # macros expanded for ComfyUI export without raising
    assert b'"type": "subgraph"' not in comfy.content
