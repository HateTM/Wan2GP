"""Tests for executor and GraphRunner: chaining, skip, cancel/partial, VRAM release and poseCamera."""
import threading
import time
from types import SimpleNamespace

import pytest

from plugins.wan2gp_studio.graph.ir import SCHEMA
from plugins.wan2gp_studio.graph.executor import execute_graph
from plugins.wan2gp_studio.graph.runner import GraphRunner, GraphRunLimitError


class _FakeJob:
    def __init__(self, settings, behavior, delay=0.05, produced=None):
        self.settings = settings
        self.behavior = behavior
        self.delay = delay
        self.produced = produced
        self.done = False
        self.cancelled_called = False
        self._result = None
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        time.sleep(self.delay)
        with self._lock:
            if self.behavior == "slow":
                return  # stays running until cancel() flips done
            if self.behavior == "fail":
                self._result = SimpleNamespace(success=False, cancelled=False, errors=["synthetic failure"], generated_files=[])
            elif self.behavior == "cancel":
                self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
            else:
                self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=[self.produced])
            self.done = True

    def result(self, timeout=None):
        deadline = time.time() + (timeout or 5)
        while not self.done and time.time() < deadline:
            time.sleep(0.02)
        return self._result

    def cancel(self):
        with self._lock:
            self.cancelled_called = True
            self.behavior = "cancel"
            self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
            self.done = True


class _FakeSession:
    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.tasks = []
        self.jobs = []
        self.lock = threading.Lock()

    def get_default_settings(self, model_type):
        return {"model_type": model_type, "num_inference_steps": 4, "resolution": "512x512", "seed": -1}

    def submit_task(self, settings, callbacks=None):
        with self.lock:
            self.tasks.append(dict(settings))
            idx = len(self.tasks)
        if settings.get("prompt") == "FAIL":
            job = _FakeJob(settings, "fail", delay=0.05)
        elif settings.get("prompt") == "SLOW":
            job = _FakeJob(settings, "slow", delay=0.2)
        else:
            out = self.tmp_path / f"gen_{idx}.png"
            out.write_bytes(b"fake-png")
            job = _FakeJob(settings, "ok", delay=0.03, produced=str(out))
        with self.lock:
            self.jobs.append(job)
        return job

    def create_input_file(self, name="in.png"):
        p = self.tmp_path / name
        p.write_bytes(b"input")
        return str(p)


class _FakePlugin:
    def __init__(self):
        self.releases = []

    def release_model(self):
        self.releases.append(time.time())


def _two_gen_graph():
    return {
        "schema": SCHEMA,
        "name": "chain-test",
        "graph_settings": {},
        "nodes": [
            {
                "id": "a",
                "type": "generate_image",
                "params": {"model_type": "fake_img", "prompt": "first", "poseCamera": {"joints": {"shoulderL": {"x": 1, "y": 2, "z": 3}}}},
            },
            {"id": "b", "type": "generate_video", "params": {"model_type": "fake_vid", "prompt": "second"}},
        ],
        "edges": [
            {"id": "e1", "source": {"node": "a", "port": "output"}, "target": {"node": "b", "port": "image_start"}},
        ],
    }


def test_executor_chains_output_to_image_start_and_excludes_pose_camera(tmp_path):
    session = _FakeSession(tmp_path)
    events = []
    result = execute_graph(
        session,
        _two_gen_graph(),
        output_root=tmp_path / "out",
        on_node=lambda nid, state, res: events.append((nid, state)),
    )
    assert len(session.tasks) == 2
    first_task, second_task = session.tasks
    assert first_task["model_type"] == "fake_img"
    assert "poseCamera" not in first_task
    assert "poseCamera" not in second_task
    assert second_task.get("image_start") and second_task["image_start"].endswith(".png")
    assert ("a", "done") in events and ("b", "done") in events
    assert len(result.outputs) == 1  # only leaf output of node b


def test_disabled_node_is_skipped(tmp_path):
    session = _FakeSession(tmp_path)
    graph = {
        "schema": SCHEMA,
        "nodes": [
            {"id": "n1", "type": "generate_image", "enabled": False, "params": {"model_type": "m", "prompt": "skip me"}},
            {"id": "n2", "type": "generate_image", "params": {"model_type": "m", "prompt": "run me"}},
        ],
        "edges": [],
    }
    states = {}
    execute_graph(session, graph, output_root=tmp_path / "out", on_node=lambda nid, st, r: states.__setitem__(nid, st))
    assert states["n1"] == "skipped"
    assert len(session.tasks) == 1 and session.tasks[0]["prompt"] == "run me"


def test_runner_cancel_partial_outputs_and_vram_release(tmp_path):
    session = _FakeSession(tmp_path)
    plugin = _FakePlugin()
    runner = GraphRunner(plugin, output_root=tmp_path / "out", session_provider=lambda: session)

    # Graph: fast node A produces file, then slow node B blocks until cancelled.
    graph = {
        "schema": SCHEMA,
        "name": "cancel-partial",
        "nodes": [
            {"id": "a", "type": "generate_image", "params": {"model_type": "m", "prompt": "FAST"}},
            {"id": "b", "type": "generate_image", "params": {"model_type": "m", "prompt": "SLOW"}},
        ],
        "edges": [],
    }
    started = runner.start_run(graph)
    run_id = started["run_id"]
    # Wait until node b starts running.
    deadline = time.time() + 5
    while time.time() < deadline:
        snap = runner.snapshot(run_id)
        if snap["nodes"].get("b") == "running":
            break
        time.sleep(0.02)
    assert runner.cancel(run_id) is True
    deadline = time.time() + 5
    while time.time() < deadline:
        snap = runner.snapshot(run_id)
        if snap["status"] == "cancelled":
            break
        time.sleep(0.05)
    assert snap["status"] == "cancelled"
    assert snap["partial"] is True
    assert len(snap["outputs"]) >= 1  # file from node a kept
    # generation_started was True on fail/cancel -> release_model called. The worker releases in its
    # finally block, right after publishing the status, so the call may land a moment later.
    deadline = time.time() + 5
    while time.time() < deadline and not plugin.releases:
        time.sleep(0.02)
    assert len(plugin.releases) == 1
    # Pose/UI node snapshot retains params.poseCamera in graph if provided.


def test_runner_does_not_release_vram_while_sibling_run_active(tmp_path):
    session = _FakeSession(tmp_path)
    plugin = _FakePlugin()
    runner = GraphRunner(plugin, output_root=tmp_path / "out", session_provider=lambda: session)

    slow_graph = {
        "schema": SCHEMA,
        "name": "long-sibling",
        "nodes": [{"id": "s", "type": "generate_image", "params": {"model_type": "m", "prompt": "SLOW"}}],
        "edges": [],
    }
    r1 = runner.start_run(slow_graph)["run_id"]
    time.sleep(0.15)  # r1 is actively running a generation node

    fail_graph = {
        "schema": SCHEMA,
        "name": "failing-run",
        "nodes": [{"id": "f", "type": "generate_image", "params": {"model_type": "m", "prompt": "FAIL"}}],
        "edges": [],
    }
    r2 = runner.start_run(fail_graph)["run_id"]
    deadline = time.time() + 5
    while time.time() < deadline:
        if runner.snapshot(r2)["status"] == "failed":
            break
        time.sleep(0.02)
    # Sibling r1 is still active -> no release_model yet!
    assert runner.snapshot(r1)["status"] == "running"
    assert plugin.releases == []

    # Cancel r1 (generation_started True, now no other active run) -> release happens once.
    runner.cancel(r1)
    deadline = time.time() + 5
    while time.time() < deadline:
        if runner.snapshot(r1)["status"] == "cancelled":
            break
        time.sleep(0.05)
    time.sleep(0.1)
    assert len(plugin.releases) == 1


def test_pose_camera_kept_in_graph_snapshot_but_not_in_task_settings(tmp_path):
    session = _FakeSession(tmp_path)
    plugin = _FakePlugin()
    runner = GraphRunner(plugin, output_root=tmp_path / "out", session_provider=lambda: session)
    pose = {"version": 1, "joints": {"kneeL": {"x": 45, "y": 0, "z": 0}}, "camera": {"position": [0, 1, 3], "target": [0, 1, 0], "fov": 40}}
    graph = {
        "schema": SCHEMA,
        "nodes": [{"id": "g", "type": "generate_image", "params": {"model_type": "m", "prompt": "p", "poseCamera": pose}}],
        "edges": [],
    }
    r = runner.start_run(graph)["run_id"]
    deadline = time.time() + 5
    while time.time() < deadline and runner.snapshot(r)["status"] == "running":
        time.sleep(0.03)
    snap = runner.snapshot(r)
    assert snap["status"] == "completed"
    assert snap["graph"]["nodes"][0]["params"]["poseCamera"] == pose
    assert "poseCamera" not in session.tasks[0]


def test_graph_runner_enforces_max_3_active_runs(tmp_path):
    session = _FakeSession(tmp_path)
    runner = GraphRunner(_FakePlugin(), output_root=tmp_path / "out", session_provider=lambda: session)
    g = {
        "schema": SCHEMA,
        "nodes": [{"id": "s", "type": "generate_image", "params": {"model_type": "m", "prompt": "SLOW"}}],
        "edges": [],
    }
    ids = [runner.start_run(g)["run_id"] for _ in range(3)]
    with pytest.raises(GraphRunLimitError):
        runner.start_run(g)
    for rid in ids:
        runner.cancel(rid)


def test_graph_runner_rejects_empty_graph_without_creating_run(tmp_path):
    session = _FakeSession(tmp_path)
    runner = GraphRunner(_FakePlugin(), output_root=tmp_path / "out", session_provider=lambda: session)

    with pytest.raises(ValueError, match="Add a node or choose a template"):
        runner.start_run({"schema": SCHEMA, "nodes": [], "edges": []})

    assert runner.all_runs(limit=10) == []
    assert session.tasks == []
