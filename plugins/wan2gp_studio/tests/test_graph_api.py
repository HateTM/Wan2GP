"""API tests for /api/graph/* with wan2gp-wanflow-ui disabled in plugin registry."""
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
for _p in (PLUGINS_ROOT, REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402


class _ApiJob:
    def __init__(self, settings, image_dir, callbacks):
        self.settings = settings
        self.image_dir = image_dir
        self.cancelled = False
        self.done = False
        self._result = None
        import threading
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        for _ in range(80):  # up to 8 seconds
            if self.cancelled:
                self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
                self.done = True
                return
            if self._tick >= 4 if hasattr(self, "_tick") else False:
                pass
            break
        # short deterministic run unless slow
        if self.settings.get("prompt") == "SLOW":
            for _ in range(80):
                if self.cancelled:
                    self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
                    self.done = True
                    return
                time.sleep(0.1)
        else:
            time.sleep(0.25)
        from PIL import Image
        name = f"api_graph_{int(time.time() * 1000)}.png"
        path = os.path.join(self.image_dir, name)
        Image.new("RGB", (16, 16), (120, 60, 200)).save(path)
        self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=[path])
        self.done = True

    def result(self, timeout=None):
        end = time.time() + (timeout or 15)
        while not self.done and time.time() < end:
            time.sleep(0.05)
        return self._result

    def cancel(self):
        self.cancelled = True


class _ApiSession:
    def __init__(self, root):
        self.image_dir = str(root / "images")
        os.makedirs(self.image_dir, exist_ok=True)

    def get_model_def(self, mt):
        return {"model_type": mt, "name": mt, "architecture": "fake"}

    def list_model_defs(self, **k):
        return [self.get_model_def("fake_img")]

    def list_model_metadata(self, **k):
        return [{"model_type": "fake_img", "name": "Fake Image", "main_output": ["image"], "inputs": ["text", "image"]}]

    def get_default_settings(self, mt):
        return {"model_type": mt, "prompt": "p", "resolution": "512x512", "num_inference_steps": 4}

    def submit_task(self, settings, callbacks=None):
        return _ApiJob(settings, self.image_dir, callbacks)


def _make_plugin(tmp_path, monkeypatch, wanflow_enabled=False):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins-root"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(tmp_path / "images"),
        "save_path": str(tmp_path / "videos"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    os.makedirs(tmp_path / "images", exist_ok=True)
    session = _ApiSession(tmp_path)
    plugin._get_session = lambda: session
    plugin._wanflow_enabled = lambda: wanflow_enabled
    # Fake plugin manager registry without wan2gp-wanflow-ui.
    pm = SimpleNamespace(get_all_plugins=lambda: {} if not wanflow_enabled else {"wan2gp-wanflow-ui": SimpleNamespace(version="0.2.0")})
    plugin.app = SimpleNamespace(plugin_manager=pm)
    return plugin


def test_graph_api_without_wanflow_and_legacy_status_200(tmp_path, monkeypatch):
    plugin = _make_plugin(tmp_path, monkeypatch, wanflow_enabled=False)
    app = plugin.create_web_app()
    client = TestClient(app)

    st = client.get("/api/graph/status")
    assert st.status_code == 200
    body = st.json()
    assert body["state"] == "available" and body["engine"] == "studio-native" and body["version"] == 1
    assert "generate_image" in body["node_types_v1"]

    # Legacy /api/workflow/status still returns 200 and its honest state for legacy UI.
    legacy_status = client.get("/api/workflow/status")
    assert legacy_status.status_code == 200
    assert "state" in legacy_status.json() and legacy_status.json()["state"] != "available"

    catalog = client.get("/api/graph/catalog")
    assert catalog.status_code == 200
    cbody = catalog.json()
    assert any(t["type"] == "generate_image" and t["available"] for t in cbody["node_types"])
    deferred = [t for t in cbody["node_types"] if t.get("deferred")]
    assert deferred and all(t["available"] is False and t.get("reason") for t in deferred)

    graph = {
        "schema": "wan2gp-studio-graph",
        "name": "API Graph",
        "nodes": [
            {"id": "p1", "type": "text", "params": {"text": "api test"}},
            {"id": "g1", "type": "generate_image", "params": {"model_type": "fake_img", "prompt": "gen"}},
        ],
        "edges": [{"id": "e1", "source": {"node": "p1", "port": "text"}, "target": {"node": "g1", "port": "prompt"}}],
    }
    # Validation endpoint
    val = client.post("/api/graph/validate", json={"graph": graph})
    assert val.status_code == 200 and val.json()["ok"] is True

    # CRUD
    created = client.post("/api/graph/workflows", json={"graph": graph, "name": "My Saved Graph"})
    assert created.status_code == 200, created.text
    slug = created.json()["slug"]
    assert isinstance(slug, str) and ".." not in slug
    listed = client.get("/api/graph/workflows").json()
    assert any(item["slug"] == slug for item in listed)
    loaded = client.get(f"/api/graph/workflows/{slug}")
    assert loaded.status_code == 200 and loaded.json()["graph"]["name"] == "My Saved Graph"
    updated = client.put(f"/api/graph/workflows/{slug}", json={"graph": graph, "name": "Renamed Graph"})
    assert updated.status_code == 200 and updated.json()["name"] == "Renamed Graph"
    exp = client.get(f"/api/graph/workflows/{slug}/export?format=studio")
    assert exp.status_code == 200 and "attachment" in exp.headers.get("content-disposition", "")
    exp_c = client.get(f"/api/graph/workflows/{slug}/export?format=comfyui")
    assert exp_c.status_code == 200 and exp_c.json()["format"] == "comfyui-ui"
    assert client.get("/api/graph/workflows/nonexistent-slug").status_code == 404
    assert client.delete(f"/api/graph/workflows/{slug}").status_code == 200
    assert client.delete(f"/api/graph/workflows/{slug}").status_code == 404

    # Blocks CRUD
    bsave = client.post("/api/graph/blocks", json={"graph": graph, "name": "Block A"})
    assert bsave.status_code == 200
    bid = bsave.json()["id"]
    assert client.delete(f"/api/graph/blocks/{bid}").status_code == 200

    # Import legacy + partial ComfyUI + 422
    legacy = {
        "schema": "wan2gp-wanflow-ui",
        "name": "Legacy",
        "nodes": [{"id": "t", "type": "prompt", "params": {"text": "hi"}}],
        "edges": [],
    }
    imp = client.post("/api/graph/import", json=legacy)
    assert imp.status_code == 200 and imp.json()["report"]["migrated"] is True

    bad_imp = client.post("/api/graph/import", json={"schema": "nonsense"})
    assert bad_imp.status_code == 422
    detail = bad_imp.json()["detail"]
    assert isinstance(detail, dict) and "message" in detail and "report" in detail

    # Templates
    temps = client.get("/api/graph/templates")
    assert temps.status_code == 200 and len(temps.json()) >= 6

    # Runs: start, snapshot, SSE stream until event: end, repeat
    run_resp = client.post("/api/graph/runs", json={"graph": graph, "inputs": []})
    assert run_resp.status_code == 200, run_resp.text
    run_id = run_resp.json()["run_id"]

    lines = []
    with client.stream("GET", f"/api/graph/runs/{run_id}/events") as stream:
        assert stream.status_code == 200
        for line in stream.iter_lines():
            if line:
                lines.append(line)
            if "event: end" in line:
                break
    joined = "\n".join(lines)
    assert "node" in joined and ("complete" in joined or "progress" in joined)
    assert joined.count("event: end") == 1

    snap = client.get(f"/api/graph/runs/{run_id}").json()
    assert snap["status"] == "completed"
    assert snap["engine"] == "studio-native"

    # Unified /api/tasks includes native engine field and Repeat dispatches to native runner.
    tasks = client.get("/api/tasks?summary=true").json()
    mine = next((t for t in tasks if t["id"] == run_id), None)
    assert mine is not None and mine["engine"] == "studio-native" and mine["kind"] == "workflow"

    task_rep = client.post(f"/api/tasks/{run_id}/repeat")
    assert task_rep.status_code == 200
    new_run_id = task_rep.json()["run_id"]
    assert new_run_id != run_id

    rep = client.post(f"/api/graph/runs/{run_id}/repeat")
    assert rep.status_code == 200 and rep.json()["run_id"] != run_id

    # Cancel and 409 repeat on active run.
    slow_graph = {
        "schema": "wan2gp-studio-graph",
        "nodes": [{"id": "s", "type": "generate_image", "params": {"model_type": "fake_img", "prompt": "SLOW"}}],
        "edges": [],
    }
    srun = client.post("/api/graph/runs", json={"graph": slow_graph}).json()["run_id"]
    assert client.post(f"/api/graph/runs/{srun}/repeat").status_code == 409
    cres = client.post(f"/api/graph/runs/{srun}/cancel")
    assert cres.status_code == 200 and cres.json()["status"] == "cancellation_requested"
    deadline = time.time() + 10
    while time.time() < deadline:
        st_snap = client.get(f"/api/graph/runs/{srun}").json()
        if st_snap["status"] == "cancelled":
            break
        time.sleep(0.1)
    assert st_snap["status"] == "cancelled"

    # 429 limit when 3 runs already active.
    rids = []
    for _ in range(3):
        rr = client.post("/api/graph/runs", json={"graph": slow_graph})
        if rr.status_code == 429:
            break
        rids.append(rr.json()["run_id"])
    rr_extra = client.post("/api/graph/runs", json={"graph": slow_graph})
    assert rr_extra.status_code == 429
    for rid in rids:
        client.post(f"/api/graph/runs/{rid}/cancel")


def test_graph_runs_503_when_session_unavailable(tmp_path, monkeypatch):
    plugin = _make_plugin(tmp_path, monkeypatch)
    def broken():
        raise RuntimeError("no session")
    plugin._get_session = broken
    app = plugin.create_web_app()
    client = TestClient(app)
    graph = {"schema": "wan2gp-studio-graph", "nodes": [{"id": "t", "type": "text", "params": {"text": "x"}}], "edges": []}
    resp = client.post("/api/graph/runs", json={"graph": graph})
    assert resp.status_code == 503
