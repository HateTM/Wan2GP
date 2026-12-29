import json
import os
import sys
import time
import threading
from dataclasses import dataclass
from types import SimpleNamespace

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
sys.path.insert(0, PLUGINS_ROOT)
sys.path.insert(0, REPO_ROOT)

from fastapi.testclient import TestClient  # noqa: E402

from wan2gp_studio.plugin import WanGPStudioPlugin, _dedupe_messages  # noqa: E402
from wan2gp_studio.runtime import StudioRuntime  # noqa: E402
from wan2gp_studio.runtime_jobs import JobRecord, StudioHistoryStore  # noqa: E402


def test_catalog_preserves_resolution_descriptors():
    def choices(current, model):
        return [(current, model["resolutions"][0])], current

    session = SimpleNamespace(
        list_model_metadata=lambda **kwargs: [{"model_type": "m"}],
        get_default_settings=lambda mt: {"resolution": "Square"},
    )
    runtime = SimpleNamespace(
        plugin=SimpleNamespace(_get_session=lambda: session, get_resolution_choices=choices),
        graph_model_defs=lambda: {"m": {"resolutions": ["512x512"]}},
    )
    catalog = StudioRuntime.graph_models_for_catalog(runtime)
    assert catalog[0]["resolution_choices"] == [{"label": "Square", "value": "512x512"}]


def test_dataclass_events_distinguish_instances_from_classes():
    @dataclass
    class Payload:
        step: int

    record = JobRecord("test", "m", "")
    record.emit("progress", Payload(2))
    record.emit("status", Payload)
    events, _ = record.events_after(0)
    assert [event["data"] for event in events] == [{"step": 2}, "Payload"]


def test_job_completion_waits_for_atomic_replace(tmp_path, monkeypatch):
    record = JobRecord("test", "m", "")
    plugin = SimpleNamespace(server_config={"workspaces_dir": str(tmp_path)})
    history = StudioHistoryStore(plugin, {record.id: record}, threading.Lock())
    waiting, release = threading.Event(), threading.Event()
    replace = os.replace

    def delayed_replace(src, dst):
        if dst == history.jobs_history_path():
            waiting.set()
            release.wait(5)
        replace(src, dst)

    monkeypatch.setattr(os, "replace", delayed_replace)
    worker = threading.Thread(target=history.finish_job, args=(record, "completed"))
    worker.start()
    try:
        assert waiting.wait(5)
        assert not history.jobs_history_path().exists()
        assert record.snapshot()["status"] == "submitting"
        assert record.events_after(0)[0] == []
    finally:
        release.set()
        worker.join(5)
    assert not worker.is_alive()
    assert json.loads(history.jobs_history_path().read_text(encoding="utf-8"))[0]["status"] == "completed"
    record.update_progress(SimpleNamespace(progress=20))
    assert record.snapshot()["status"] == "completed"
    assert [event["kind"] for event in record.events_after(0)[0]] == ["complete", "closed"]


def test_history_write_failure_does_not_strand_job(tmp_path, capsys):
    blocked = tmp_path / "file"
    blocked.touch()
    record = JobRecord("test", "m", "")
    plugin = SimpleNamespace(server_config={"workspaces_dir": str(blocked)})
    history = StudioHistoryStore(plugin, {record.id: record}, threading.Lock())
    history.finish_job(record, "failed", error="submission failed")
    assert "persist failed" in capsys.readouterr().out
    assert record.snapshot()["status"] == "failed"
    assert record.errors == ["submission failed"]
    assert [event["kind"] for event in record.events_after(0)[0]] == ["error", "closed"]


class FakeJob:
    def __init__(self):
        self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=["/tmp/out.png"])

    def result(self, timeout=None):
        return self._result

    def cancel(self):
        pass


class StubSession:
    def get_model_def(self, model_type):
        return {"model_type": model_type}

    def submit_task(self, settings, callbacks=None):
        return FakeJob()


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "empty-plugins"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(tmp_path / "images"),
        "save_path": str(tmp_path / "videos"),
        "audio_save_path": str(tmp_path / "audio"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    plugin._get_session = lambda: StubSession()
    return TestClient(plugin.create_web_app())


def test_dedupe_messages_keeps_order():
    assert _dedupe_messages(["a", "a", "b", "a"]) == ["a", "b"]
    assert _dedupe_messages([]) == []


def test_task_lists_keep_all_active_items_beyond_history_cap():
    from fastapi import FastAPI
    from wan2gp_studio.routes.jobs import register_job_routes

    class FakeJob:
        def __init__(self, job_id, status, created_at):
            self.id = job_id
            self.created_at = created_at
            self._status = status

        def snapshot(self, include_settings=True):
            return {
                "id": self.id,
                "status": self._status,
                "model_type": "demo",
                "progress": 0,
                "message": "",
                "phase": "queued",
                "generated_files": [],
                "errors": [],
                "created_at": self.created_at,
            }

    def terminal(job_id, created_at):
        return {
            "id": job_id,
            "status": "completed",
            "model_type": "demo",
            "progress": 100,
            "message": "Completed",
            "phase": "completed",
            "generated_files": [],
            "errors": [],
            "created_at": created_at,
        }

    active_jobs = {f"job-{i}": FakeJob(f"job-{i}", "running", 1000 + i) for i in range(50)}
    active_runs = [
        {
            "id": f"wf-{i}", "status": "running", "name": "Workflow", "progress": 10,
            "message": "", "phase": "", "outputs": [], "errors": [], "graph": {}, "created_at": 500 + i,
        }
        for i in range(3)
    ]
    disk_jobs = [terminal(f"done-{i}", i) for i in range(60)]
    rt = SimpleNamespace(
        jobs=active_jobs,
        jobs_lock=threading.Lock(),
        jobs_history_lock=threading.Lock(),
        history=SimpleNamespace(
            jobs_history_lock=threading.Lock(),
            read_disk_jobs_unlocked=lambda: [dict(item) for item in disk_jobs],
            read_disk_runs=lambda: [],
        ),
        graph_runner=SimpleNamespace(all_runs=lambda limit=50: list(active_runs)),
    )
    app = FastAPI()
    register_job_routes(app, rt)
    client = TestClient(app)

    tasks = client.get("/api/tasks?summary=true").json()
    task_ids = {task["id"] for task in tasks}
    assert {f"job-{i}" for i in range(50)} <= task_ids
    assert {f"wf-{i}" for i in range(3)} <= task_ids
    assert sum(1 for task in tasks if task["status"] == "completed") == 50
    assert len(tasks) == 53 + 50

    jobs = client.get("/api/jobs").json()
    assert {job["id"] for job in jobs} >= {f"job-{i}" for i in range(50)}
    assert sum(1 for job in jobs if job["status"] == "completed") == 50
    assert len(jobs) == 100


def test_job_sse_supports_cursor(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post("/api/jobs", json={"settings": {"model_type": "demo", "prompt": "x"}})
    assert response.status_code == 200, response.text
    job_id = response.json()["job_id"]

    deadline = time.time() + 10
    status = None
    while time.time() < deadline:
        status = client.get(f"/api/jobs/{job_id}").json()["status"]
        if status in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.05)
    assert status == "completed"

    full = client.get(f"/api/jobs/{job_id}/events?cursor=0")
    assert full.status_code == 200
    assert "event: end" in full.text
    assert full.text.count("id: ") >= 2

    tail = client.get(f"/api/jobs/{job_id}/events?cursor=999999")
    assert tail.status_code == 200
    assert "id: " not in tail.text
    assert "event: end" in tail.text

    header = client.get(f"/api/jobs/{job_id}/events", headers={"Last-Event-ID": "999999"})
    assert "id: " not in header.text
    assert "event: end" in header.text


def test_job_repeat_resubmits_the_same_settings(tmp_path, monkeypatch):
    """Generation History: a finished job can be re-submitted with its
    original settings through POST /api/jobs/{id}/repeat."""
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "empty-plugins"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(tmp_path / "images"),
        "save_path": str(tmp_path / "videos"),
        "audio_save_path": str(tmp_path / "audio"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    session = StubSession()
    session.submitted = []
    original_submit = session.submit_task

    def tracking_submit(settings, callbacks=None):
        session.submitted.append(json.loads(json.dumps(settings)))
        return original_submit(settings, callbacks=callbacks)

    session.submit_task = tracking_submit
    plugin._get_session = lambda: session
    client = TestClient(plugin.create_web_app())

    settings = {"model_type": "t2v-test", "prompt": "same prompt", "steps": 4}
    first = client.post("/api/jobs", json={"settings": settings})
    assert first.status_code == 200, first.text
    job_id = first.json()["job_id"]

    repeat = client.post(f"/api/jobs/{job_id}/repeat")
    assert repeat.status_code == 200, repeat.text
    repeat_id = repeat.json()["job_id"]
    assert repeat_id != job_id

    deadline = time.time() + 10
    while time.time() < deadline and len(session.submitted) < 2:
        time.sleep(0.1)
    assert session.submitted == [settings, settings]

    detail = client.get(f"/api/jobs/{job_id}").json()
    assert detail["settings"]["prompt"] == "same prompt"


def test_job_submission_normalizes_queue_split_prompt_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "empty-plugins"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(tmp_path / "images"),
        "save_path": str(tmp_path / "videos"),
        "audio_save_path": str(tmp_path / "audio"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    session = StubSession()
    session.submitted = []

    def tracking_submit(settings, callbacks=None):
        session.submitted.append(json.loads(json.dumps(settings)))
        return FakeJob()

    session.submit_task = tracking_submit
    plugin._get_session = lambda: session
    client = TestClient(plugin.create_web_app())

    response = client.post(
        "/api/jobs",
        json={
            "settings": {
                "model_type": "t2v-test",
                "prompt": "paragraph one\n\nparagraph two",
                "multi_prompts_gen_type": "PG",
            }
        },
    )
    assert response.status_code == 200, response.text
    assert session.submitted == [
        {
            "model_type": "t2v-test",
            "prompt": "paragraph one\n\nparagraph two",
            "multi_prompts_gen_type": "FG",
        }
    ]


def test_job_repeat_unknown_job_returns_404(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "empty-plugins"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {"workspaces_dir": str(tmp_path / "workspaces")}
    plugin._get_session = lambda: StubSession()
    client = TestClient(plugin.create_web_app())
    assert client.post("/api/jobs/does-not-exist/repeat").status_code == 404


def test_finished_jobs_persist_and_repeat_after_restart(tmp_path, monkeypatch):
    """V4.4: terminal jobs survive a host restart via the on-disk history,
    and a restart-era repeat resubmits the stored settings."""
    from fastapi.testclient import TestClient as _TC
    from wan2gp_studio.plugin import WanGPStudioPlugin as _Plugin

    workspaces = tmp_path / "workspaces"

    def build():
        monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "empty-plugins"))
        plugin = _Plugin()
        plugin.server_config = {
            "image_save_path": str(tmp_path / "images"),
            "save_path": str(tmp_path / "videos"),
            "audio_save_path": str(tmp_path / "audio"),
            "workspaces_dir": str(workspaces),
        }
        session = StubSession()
        plugin._get_session = lambda: session
        return _TC(plugin.create_web_app()), session

    client, _ = build()
    settings = {"model_type": "t2v-test", "prompt": "persist me"}
    first = client.post("/api/jobs", json={"settings": settings})
    assert first.status_code == 200, first.text
    job_id = first.json()["job_id"]
    deadline = time.time() + 10
    while time.time() < deadline:
        if client.get(f"/api/jobs/{job_id}").json().get("status") == "completed":
            break
        time.sleep(0.1)
    history_path = workspaces / "studio" / "studio_jobs.json"
    assert history_path.is_file()
    assert any(item["id"] == job_id for item in json.loads(history_path.read_text(encoding="utf-8")))

    # "restart": a brand-new plugin instance over the same workspaces dir
    client2, session2 = build()
    listing = client2.get("/api/jobs").json()
    assert any(job["id"] == job_id for job in listing), listing
    repeat = client2.post(f"/api/jobs/{job_id}/repeat")
    assert repeat.status_code == 200, repeat.text
    deadline = time.time() + 10
    while time.time() < deadline and len(getattr(session2, "submitted", [])) < 1:
        time.sleep(0.1)
