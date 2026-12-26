"""Step memoization at work: reuse of completed node outputs, run-up-to-node and retry of a failed run.

The executor, the ``GraphRunner`` and ``/api/graph/*`` share one counting session: every generation and
post-processing job it receives is recorded, ``FAIL`` in a prompt fails the generation.
"""
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from wan2gp_studio.graph import media_ops
from wan2gp_studio.graph.cache import OutputReuse, cache_index
from wan2gp_studio.graph.executor import execute_graph
from wan2gp_studio.graph.ir import SCHEMA
from wan2gp_studio.graph.runner import GraphRunConflictError, GraphRunner
from wan2gp_studio.graph.scope import run_scope
from wan2gp_studio.plugin import WanGPStudioPlugin

TERMINAL = {"completed", "failed", "cancelled"}


class _Job:
    def __init__(self, files, error=None):
        self.done = True
        self._result = SimpleNamespace(
            success=error is None, cancelled=False, errors=[error] if error else [], generated_files=files,
        )

    def result(self, timeout=None):
        return self._result


class _CountingSession:
    """Records every job it is given and answers at once with a fresh file (``gen_<n>.png``, ``post_<n>.png``)."""

    def __init__(self, files_dir):
        self.files_dir = Path(files_dir)
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.tasks = []
        self.media_calls = []
        self.fail_generation = False
        self.fail_postprocess = False
        self._lock = threading.Lock()

    def get_default_settings(self, model_type):
        return {"model_type": model_type, "seed": -1}

    def get_model_def(self, model_type):
        return {"model_type": model_type}

    def _file(self, prefix, index):
        path = self.files_dir / f"{prefix}_{index}.png"
        path.write_bytes(b"png")
        return str(path)

    def submit_task(self, settings, callbacks=None):
        with self._lock:
            self.tasks.append(dict(settings))
            index = len(self.tasks)
        if self.fail_generation and "FAIL" in str(settings.get("prompt", "")):
            return _Job([], error=f"synthetic failure #{index}")
        return _Job([self._file("gen", index)])

    def submit_media_postprocessing(self, media_source, **kwargs):
        with self._lock:
            self.media_calls.append({"media_source": media_source, **kwargs})
            index = len(self.media_calls)
        if self.fail_postprocess:
            return _Job([], error="post-processor weights are missing")
        return _Job([self._file("post", index)])


class _Plugin:
    def release_model(self):
        return None


def _edge(source, source_port, target, target_port):
    return {"id": f"{source}.{source_port}->{target}.{target_port}", "source": {"node": source, "port": source_port}, "target": {"node": target, "port": target_port}}


def _chain(prompt="cat", *, seed=7, multiplier=2, extra=()):
    """text ``t`` -> generate_image ``g`` -> postprocess ``p``."""
    return {
        "schema": SCHEMA,
        "name": "resume-test",
        "nodes": [
            {"id": "t", "type": "text", "params": {"text": prompt}},
            {"id": "g", "type": "generate_image", "params": {"model_type": "m", "seed": seed}},
            {"id": "p", "type": "postprocess", "params": {"process_type": "spatial_upsampling", "method": "lanczos", "parameters": {"multiplier": multiplier}}},
            *extra,
        ],
        "edges": [_edge("t", "text", "g", "prompt"), _edge("g", "output", "p", "media")],
    }


def _recorder(states):
    """``on_node`` keeping the settled state of every node, in execution order."""
    return lambda node_id, state, _result: states.append((node_id, state)) if state != "running" else None


def _run(session, tmp_path, graph, catalog, **kwargs):
    return execute_graph(session, graph, output_root=tmp_path / "out", processor_catalog=catalog, **kwargs)


def _index(*results):
    return cache_index([{"created_at": index + 1, "node_outputs": result.node_outputs} for index, result in enumerate(results)])


def _counts(session):
    return len(session.tasks), len(session.media_calls)


# -- executor --------------------------------------------------------------------------------

def test_executor_takes_matching_outputs_from_earlier_runs(tmp_path, processor_catalog):
    session = _CountingSession(tmp_path / "files")
    first = _run(session, tmp_path, _chain(), processor_catalog)
    assert _counts(session) == (1, 1)
    assert set(first.node_outputs) == {"t", "g", "p"} and first.reused == []
    assert first.node_outputs["g"]["run_id"] == "" and first.node_outputs["p"]["volatile"] is False

    states = []
    second = _run(session, tmp_path, _chain(), processor_catalog, reuse=OutputReuse(_index(first)), on_node=_recorder(states))
    assert _counts(session) == (1, 1)  # nothing ran
    assert states == [("t", "reused"), ("g", "reused"), ("p", "reused")]
    assert second.reused == ["t", "g", "p"]
    assert second.outputs == first.outputs and second.node_values == first.node_values
    assert second.node_outputs == first.node_outputs  # the run keeps what it reused, as its own checkpoint
    assert second.node_outputs is not first.node_outputs


def test_only_the_edited_node_runs_again(tmp_path, processor_catalog):
    session = _CountingSession(tmp_path / "files")
    first = _run(session, tmp_path, _chain(), processor_catalog)
    reuse = OutputReuse(_index(first))

    states = []
    _run(session, tmp_path, _chain(multiplier=4), processor_catalog, reuse=reuse, on_node=_recorder(states))
    assert states == [("t", "reused"), ("g", "reused"), ("p", "done")]
    assert _counts(session) == (1, 2)  # editing the upscale parameter cost one post-process, no generation

    states.clear()
    _run(session, tmp_path, _chain(prompt="dog"), processor_catalog, reuse=reuse, on_node=_recorder(states))
    assert states == [("t", "done"), ("g", "done"), ("p", "done")]  # a new prompt is a new image is a new upscale
    assert _counts(session) == (2, 3)


def test_random_nodes_and_what_they_feed_run_again(tmp_path, processor_catalog):
    session = _CountingSession(tmp_path / "files")
    first = _run(session, tmp_path, _chain(seed=-1), processor_catalog)
    assert first.node_outputs["g"]["volatile"] is True

    states = []
    _run(session, tmp_path, _chain(seed=-1), processor_catalog, reuse=OutputReuse(_index(first)), on_node=_recorder(states))
    assert states == [("t", "reused"), ("g", "done"), ("p", "done")]
    assert _counts(session) == (2, 2)  # a random seed always draws again


def test_outputs_whose_files_are_gone_are_not_reused(tmp_path, processor_catalog):
    session = _CountingSession(tmp_path / "files")
    first = _run(session, tmp_path, _chain(), processor_catalog)
    Path(first.node_outputs["g"]["values"]["output"]).unlink()

    states = []
    _run(session, tmp_path, _chain(), processor_catalog, reuse=OutputReuse(_index(first)), on_node=_recorder(states))
    assert states == [("t", "reused"), ("g", "done"), ("p", "done")]
    assert _counts(session) == (2, 2)


def test_reused_nodes_declare_their_variables(tmp_path, processor_catalog):
    def graph(seed):
        return {
            "schema": SCHEMA,
            "nodes": [
                {"id": "style", "type": "text", "params": {"text": "cinematic", "variable_name": "style"}},
                {"id": "g", "type": "generate_image", "params": {"model_type": "m", "seed": seed, "prompt": "$style cat"}},  # no edge
                _chain()["nodes"][2],
            ],
            "edges": [_edge("g", "output", "p", "media")],
        }

    session = _CountingSession(tmp_path / "files")
    first = _run(session, tmp_path, graph(7), processor_catalog)
    assert session.tasks[0]["prompt"] == "cinematic cat"
    states = []
    _run(session, tmp_path, graph(8), processor_catalog, reuse=OutputReuse(_index(first)), on_node=_recorder(states))
    assert states == [("style", "reused"), ("g", "done"), ("p", "done")]
    assert session.tasks[1]["prompt"] == "cinematic cat"  # the reused text node declared ``style`` again


def test_run_up_to_a_node_leaves_the_rest_out(tmp_path, processor_catalog):
    session = _CountingSession(tmp_path / "files")
    graph = _chain()
    scope = run_scope(graph["nodes"], graph["edges"], "g")
    states = []
    result = _run(session, tmp_path, graph, processor_catalog, scope=scope, on_node=_recorder(states))
    assert states == [("t", "done"), ("g", "done"), ("p", "excluded")]
    assert _counts(session) == (1, 0)
    assert result.outputs == [result.node_outputs["g"]["values"]["output"]]  # the image is the leaf of what ran
    assert result.scope == {"t", "g"}

    broken = _chain(multiplier=4)
    broken["nodes"][2]["params"]["method"] = "nope"
    with pytest.raises(ValueError, match="unknown spatial_upsampling processor 'nope'"):
        _run(session, tmp_path, broken, processor_catalog)
    _run(session, tmp_path, broken, processor_catalog, scope=scope)  # a node outside the run does not block it
    assert len(session.tasks) == 2


def test_media_operation_files_are_named_after_the_node_content(tmp_path, processor_catalog, monkeypatch):
    def fake_trim(video, start, duration, output, cancel_check=None):
        Path(output).write_bytes(b"mp4")
        return str(output)

    monkeypatch.setattr(media_ops, "trim", fake_trim)
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"mp4")

    def trim_graph(start):
        return {
            "schema": SCHEMA,
            "nodes": [
                {"id": "in", "type": "input_video", "params": {"path": str(clip)}},
                {"id": "cut", "type": "ffmpeg_trim", "params": {"start": start, "duration": 2}},
            ],
            "edges": [_edge("in", "video", "cut", "video")],
        }

    session = _CountingSession(tmp_path / "files")
    first = _run(session, tmp_path, trim_graph(1), processor_catalog)
    second = _run(session, tmp_path, trim_graph(3), processor_catalog)
    assert len({Path(result.outputs[0]).name for result in (first, second)}) == 2  # the second cut got its own file
    assert Path(first.outputs[0]).name == f"cut_{first.node_outputs['cut']['content_hash'][:12]}_trim.mp4"
    again = _run(session, tmp_path, trim_graph(1), processor_catalog, reuse=OutputReuse(_index(first, second)))
    assert again.reused == ["in", "cut"] and again.outputs == first.outputs


# -- GraphRunner -----------------------------------------------------------------------------

def _runner(tmp_path, session, **kwargs):
    return GraphRunner(_Plugin(), output_root=tmp_path / "out", session_provider=lambda: session, **kwargs)


def _wait(runner, run_id, status="completed"):
    deadline = time.time() + 15
    while time.time() < deadline:
        snapshot = runner.snapshot(run_id)
        if snapshot["status"] in TERMINAL:
            break
        time.sleep(0.02)
    assert snapshot["status"] == status, snapshot["errors"]
    return snapshot


def test_runner_reuses_outputs_only_when_asked(tmp_path, injected_processor_catalog):
    session = _CountingSession(tmp_path / "files")
    runner = _runner(tmp_path, session)
    first = _wait(runner, runner.start_run(_chain())["run_id"])
    assert set(first["node_outputs"]) == {"t", "g", "p"} and first["reused"] == [] and first["reuse_cached"] is False

    second = _wait(runner, runner.start_run(_chain())["run_id"])
    assert _counts(session) == (2, 2)  # reuse is opt-in

    started = runner.start_run(_chain(), reuse_cached=True)
    assert started["up_to"] is None and started["retry_of"] is None
    snapshot = _wait(runner, started["run_id"])
    assert snapshot["reused"] == ["t", "g", "p"]
    assert snapshot["nodes"] == {"t": "reused", "g": "reused", "p": "reused"}
    assert snapshot["outputs"] == second["outputs"] and snapshot["reuse_cached"] is True  # the newest outputs on record
    assert _counts(session) == (2, 2)
    assert runner.run_record(started["run_id"])["node_outputs"] == snapshot["node_outputs"]  # persisted with the run


def test_runner_retry_continues_a_failed_run_from_its_failed_node(tmp_path, injected_processor_catalog):
    session = _CountingSession(tmp_path / "files")
    session.fail_generation = True
    runner = _runner(tmp_path, session)
    failed = runner.start_run(_chain("FAIL please"))["run_id"]
    snapshot = _wait(runner, failed, "failed")
    assert snapshot["nodes"] == {"t": "done", "g": "error", "p": "queued"} and snapshot["failed_node"] == "g"
    assert set(snapshot["node_outputs"]) == {"t"}

    session.fail_generation = False
    started = runner.retry_run(failed)
    assert started["retry_from"] == "g" and started["retry_of"] == failed
    snapshot = _wait(runner, started["run_id"])
    assert snapshot["nodes"] == {"t": "reused", "g": "done", "p": "done"}
    assert len(session.tasks) == 2  # the failed generation, then the one that worked

    with pytest.raises(GraphRunConflictError, match="Only a failed or cancelled"):
        runner.retry_run(started["run_id"])
    with pytest.raises(KeyError):
        runner.retry_run("unknown-run")


def test_retry_keeps_the_random_outputs_of_the_run_it_continues(tmp_path, injected_processor_catalog):
    session = _CountingSession(tmp_path / "files")
    session.fail_postprocess = True
    runner = _runner(tmp_path, session)
    failed = runner.start_run(_chain(seed=-1))["run_id"]
    snapshot = _wait(runner, failed, "failed")
    assert snapshot["failed_node"] == "p" and snapshot["node_outputs"]["g"]["volatile"] is True

    session.fail_postprocess = False
    started = runner.retry_run(failed)
    assert started["retry_from"] == "p"
    snapshot = _wait(runner, started["run_id"])
    assert snapshot["nodes"] == {"t": "reused", "g": "reused", "p": "done"}
    assert len(session.tasks) == 1  # the image the failed run drew is the one that gets upscaled

    snapshot = _wait(runner, runner.start_run(_chain(seed=-1), reuse_cached=True)["run_id"])  # a plain run draws again
    assert snapshot["nodes"]["g"] == "done" and len(session.tasks) == 2


def test_runner_run_up_to_node(tmp_path, injected_processor_catalog):
    session = _CountingSession(tmp_path / "files")
    runner = _runner(tmp_path, session)
    started = runner.start_run(_chain(), up_to="g")
    assert started["up_to"] == "g" and started["nodes"] == {"t": "queued", "g": "queued", "p": "excluded"}
    snapshot = _wait(runner, started["run_id"])
    assert snapshot["nodes"] == {"t": "done", "g": "done", "p": "excluded"} and snapshot["up_to"] == "g"
    assert session.media_calls == []
    with pytest.raises(ValueError, match="not in the graph"):
        runner.start_run(_chain(), up_to="nope")


def test_runner_reuses_outputs_persisted_by_earlier_sessions(tmp_path, injected_processor_catalog):
    session = _CountingSession(tmp_path / "files")
    persisted = []
    runner = _runner(tmp_path, session, on_finished=persisted.append)
    first = _wait(runner, runner.start_run(_chain())["run_id"])

    restarted = _runner(tmp_path, session, history_provider=lambda: persisted)  # a new process reading studio_runs.json
    snapshot = _wait(restarted, restarted.start_run(_chain(), reuse_cached=True)["run_id"])
    assert snapshot["reused"] == ["t", "g", "p"] and snapshot["outputs"] == first["outputs"]
    assert len(session.tasks) == 1

    report = restarted.cache_report(_chain())["nodes"]
    assert {node_id: info["cached"] for node_id, info in report.items()} == {"t": True, "g": True, "p": True}
    assert all(info["volatile"] is False and len(info["hash"]) == 16 for info in report.values())
    random = restarted.cache_report(_chain(seed=-1))["nodes"]
    assert random["t"]["cached"] is True and random["g"]["cached"] is False and random["g"]["volatile"] is True
    assert random["p"]["cached"] is False  # it would be fed another image


# -- HTTP API --------------------------------------------------------------------------------

def _make_plugin(session, tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins-root"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(tmp_path / "images"),
        "save_path": str(tmp_path / "videos"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    plugin._get_session = lambda: session
    return plugin


def _wait_client(client, run_id, status="completed"):
    deadline = time.time() + 15
    while time.time() < deadline:
        snapshot = client.get(f"/api/graph/runs/{run_id}").json()
        if snapshot["status"] in TERMINAL:
            break
        time.sleep(0.05)
    assert snapshot["status"] == status, snapshot["errors"]
    return snapshot


def test_graph_run_api_reuse_up_to_and_retry(tmp_path, monkeypatch, injected_processor_catalog):
    session = _CountingSession(tmp_path / "files")
    client = TestClient(_make_plugin(session, tmp_path, monkeypatch).create_web_app())
    graph = _chain()

    first = client.post("/api/graph/runs", json={"graph": graph}).json()["run_id"]
    _wait_client(client, first)
    check = client.post("/api/graph/cache/check", json={"graph": graph})
    assert check.status_code == 200
    assert {node_id: info["cached"] for node_id, info in check.json()["nodes"].items()} == {"t": True, "g": True, "p": True}
    assert client.post("/api/graph/cache/check", json={}).status_code == 400

    partial = client.post("/api/graph/runs", json={"graph": graph, "up_to": "g", "reuse_cached": True}).json()
    snapshot = _wait_client(client, partial["run_id"])
    assert snapshot["nodes"] == {"t": "reused", "g": "reused", "p": "excluded"} and snapshot["up_to"] == "g"
    assert client.post("/api/graph/runs", json={"graph": graph, "up_to": "nope"}).status_code == 400

    session.fail_generation = True
    failed = client.post("/api/graph/runs", json={"graph": _chain("FAIL")}).json()["run_id"]
    assert _wait_client(client, failed, "failed")["failed_node"] == "g"

    session.fail_generation = False
    retried = client.post(f"/api/graph/runs/{failed}/retry", content=b"")  # an empty body retries the run's own graph
    assert retried.status_code == 200, retried.text
    assert retried.json()["retry_from"] == "g" and retried.json()["retry_of"] == failed
    snapshot = _wait_client(client, retried.json()["run_id"])
    assert snapshot["nodes"] == {"t": "reused", "g": "done", "p": "done"} and snapshot["retry_of"] == failed
    assert set(snapshot["node_outputs"]) == {"t", "g", "p"}

    assert client.post(f"/api/graph/runs/{retried.json()['run_id']}/retry", json={}).status_code == 409  # completed
    assert client.post("/api/graph/runs/unknown/retry", json={}).status_code == 404
    assert client.post("/api/graph/runs/unknown/retry", content=b"not json").status_code == 400
    listed = next(task for task in client.get("/api/tasks").json() if task["id"] == retried.json()["run_id"])
    assert listed["kind"] == "workflow" and "node_outputs" not in listed  # history stays out of the task list
