import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins"))
sys.path.insert(0, str(ROOT))

from shared.utils import generation_overrides  # noqa: E402
from wan2gp_studio import bench  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402
from wan2gp_studio.runtime import StudioRuntime  # noqa: E402

MODEL_DEFS = {
    "bench_video": {
        "model_type": "bench_video",
        "name": "Bench Video",
        "architecture": "bench_video_arch",
        "image_prompt_types_allowed": "SE",
        "image_ref_choices": {"choices": [["Reference", "I"]]},
    },
    "bench_ref_only": {
        "model_type": "bench_ref_only",
        "name": "Ref Only",
        "architecture": "bench_ref_arch",
        "image_prompt_types_allowed": "",
        "image_ref_choices": {"choices": [["Reference", "I"]]},
        "resolutions": [["Square", "512x512"], ["Portrait", "480x832"]],
        "lock_resolutions": True,
    },
}

MODEL_RECORDS = [
    {
        "model_type": "bench_video",
        "name": "Bench Video",
        "family_label": "Test",
        "base_model_type": "bench_video_arch",
        "availability": {"status": "available"},
        "media_inputs": {"image": {"start": True, "end": True, "reference": True}},
        "capabilities": {"text_to_video": True},
    },
    {
        "model_type": "bench_ref_only",
        "name": "Ref Only",
        "family_label": "Test",
        "base_model_type": "bench_ref_arch",
        "availability": {"status": "available"},
        "media_inputs": {"image": {"reference": True}},
        "capabilities": {"text_to_video": True},
    },
]

DEFAULT_SETTINGS = {
    "prompt": "",
    "resolution": "832x480",
    "video_length": 81,
    "num_inference_steps": 20,
    "sample_solver": "unipc",
    "flow_shift": 5,
    "guidance_scale": 5,
    "guidance_phases": 1,
    "image_prompt_type": "",
    "video_prompt_type": "",
    "audio_prompt_type": "",
    "overrides": "",
    "config": "",
    "force_fps": 16,
    "batch_size": 1,
    "repeat_generation": 1,
}

HOST = SimpleNamespace(
    attention_modes_supported=["sdpa", "sage2"],
    override_attention_modes_installed=["sdpa", "sage2"],
    attention_kit=SimpleNamespace(chunker="default"),
)


class FakeSession:
    def __init__(self, job_factory):
        self.job_factory = job_factory
        self.submitted = []

    def get_model_def(self, model_type):
        model = MODEL_DEFS.get(model_type)
        return dict(model) if model else None

    def get_default_settings(self, model_type):
        return {**DEFAULT_SETTINGS, "model_type": model_type}

    def get_model_availability(self, model_type):
        return {"status": "available"}

    def list_model_metadata(self, **kwargs):
        records = [dict(record) for record in MODEL_RECORDS]
        model_type = kwargs.get("model_type")
        if model_type:
            records = [record for record in records if record["model_type"] == model_type]
        return records

    def submit_task(self, settings, callbacks=None):
        self.submitted.append(dict(settings))
        return self.job_factory(settings)


class InstantJob:
    def __init__(self, settings=None, *, success=True):
        self._result = SimpleNamespace(success=success, cancelled=False,
                                       errors=[] if success else ["generation failed"],
                                       generated_files=[])

    def result(self, timeout=None):
        return self._result

    def cancel(self):
        pass


class SlowJob:
    def __init__(self, settings=None):
        self.cancelled = False
        self.release = threading.Event()

    def result(self, timeout=None):
        self.release.wait(10)
        return SimpleNamespace(success=False, cancelled=self.cancelled,
                               errors=[] if self.cancelled else ["stopped"], generated_files=[])

    def cancel(self):
        self.cancelled = True
        self.release.set()


def _setup(tmp_path, monkeypatch, job_factory, *, client=False):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins"))
    monkeypatch.setitem(sys.modules, "wgp", HOST)
    monkeypatch.setattr(bench, "hardware", lambda _: dict(
        gpu="test", vram_total=12288, vram_used=0, ram_free=16000, ram_total=32000))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "workspaces_dir": str(tmp_path / "workspaces"),
        "image_save_path": str(tmp_path / "images"),
        "save_path": str(tmp_path / "videos"),
        "audio_save_path": str(tmp_path / "audio"),
    }
    session = FakeSession(job_factory)
    plugin._get_session = lambda: session
    if client:
        return TestClient(plugin.create_web_app()), session
    return StudioRuntime(plugin), session


def _start_image(tmp_path, name="start.png"):
    folder = tmp_path / "images"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    Image.new("RGB", (32, 24), (180, 40, 40)).save(path)
    return path


def test_video_models_expose_modes_attention_and_start_image(tmp_path, monkeypatch):
    client, _ = _setup(tmp_path, monkeypatch, InstantJob, client=True)
    response = client.get("/api/h3/tests/models")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["profiles"] == [0, 4, 4.5, 5]
    by_id = {item["id"]: item for item in body["models"]}
    assert by_id["bench_video"]["modes"] == ["ti2v", "fl2v", "ref2v"]
    assert by_id["bench_video"]["attention"] == ["sdpa", "sage2"]
    assert by_id["bench_video"]["start_image"] is True
    assert by_id["bench_ref_only"]["start_image"] is False
    assert by_id["bench_video"]["default_resolution"] == "832x480"
    assert any(item["value"] == "1024x1024" for item in by_id["bench_video"]["resolutions"])
    assert [item["value"] for item in by_id["bench_ref_only"]["resolutions"]] == ["512x512", "480x832"]
    assert by_id["bench_ref_only"]["default_resolution"] == "512x512"


def test_selected_start_image_modes_and_validation(tmp_path, monkeypatch):
    rt, _ = _setup(tmp_path, monkeypatch, InstantJob)
    start = _start_image(tmp_path)
    payload = {
        "model": "bench_video", "mode": "ti2v", "profile": 4, "attention": "sdpa",
        "seed": 123, "prompt": "start image", "start_image": str(start),
    }
    settings, _, plan = bench.recipe(rt, payload)
    assert settings["image_start"] == os.path.realpath(str(start))
    assert settings["image_prompt_type"] == "S"
    assert any("start.png" in note for note in plan["notes"])

    settings, _, plan = bench.recipe(rt, {**payload, "mode": "fl2v"})
    assert settings["image_start"] == os.path.realpath(str(start))
    assert settings["image_prompt_type"] == "SE"
    assert Path(settings["image_end"]).is_file()
    assert any("start.png" in note for note in plan["notes"])

    with pytest.raises(HTTPException) as error:
        bench.recipe(rt, {**payload, "mode": "ref2v"})
    assert error.value.status_code == 422 and "REF2V" in error.value.detail

    outside = tmp_path / "outside.png"
    Image.new("RGB", (32, 24), (40, 40, 180)).save(outside)
    with pytest.raises(HTTPException) as error:
        bench.recipe(rt, {**payload, "start_image": str(outside)})
    assert error.value.status_code == 422 and "uploaded file or the Library" in error.value.detail

    with pytest.raises(HTTPException) as error:
        bench.recipe(rt, {**payload, "model": "bench_ref_only"})
    assert error.value.status_code == 422 and "does not support a start image" in error.value.detail


def test_selected_resolution_applies_and_validates_against_model(tmp_path, monkeypatch):
    rt, _ = _setup(tmp_path, monkeypatch, InstantJob)
    payload = {
        "model": "bench_video", "mode": "fl2v", "profile": 4, "attention": "sdpa",
        "seed": 321, "prompt": "resolution", "resolution": "1024x1024",
    }
    settings, row, _ = bench.recipe(rt, payload)
    assert settings["resolution"] == "1024x1024"
    assert row["resolution"] == "1024x1024"
    with Image.open(settings["image_end"]) as image:
        assert image.size == (1024, 1024)

    settings, row, _ = bench.recipe(rt, {
        **payload, "model": "bench_ref_only", "mode": "ti2v", "resolution": "480x832",
    })
    assert settings["resolution"] == "480x832"
    assert row["resolution"] == "480x832"

    with pytest.raises(HTTPException) as error:
        bench.recipe(rt, {**payload, "model": "bench_ref_only", "mode": "ti2v", "resolution": "1024x1024"})
    assert error.value.status_code == 422 and "supported resolution" in error.value.detail
    with pytest.raises(HTTPException) as error:
        bench.recipe(rt, {**payload, "resolution": "wide"})
    assert error.value.status_code == 422 and "valid resolution" in error.value.detail


def test_resolution_options_use_host_getter(tmp_path, monkeypatch):
    rt, _ = _setup(tmp_path, monkeypatch, InstantJob)
    rt.plugin.get_resolution_choices = lambda current, model_def=None: (
        [("HD", "1280x720"), ("Square", "1024x1024")], current or "1280x720")
    choices, selected = bench.resolution_options(rt, MODEL_DEFS["bench_video"], {"resolution": "832x480"})
    assert choices == [{"label": "HD", "value": "1280x720"}, {"label": "Square", "value": "1024x1024"}]
    assert selected == "1280x720"
    settings, row, _ = bench.recipe(rt, {
        "model": "bench_video", "mode": "ti2v", "profile": 4, "attention": "sdpa",
        "seed": 654, "prompt": "host", "resolution": "1024x1024",
    })
    assert settings["resolution"] == "1024x1024"
    assert row["resolution"] == "1024x1024"


def _wait_for(predicate, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("Timed out waiting for benchmark auto sweep")


def test_auto_sweep_iterates_profiles_and_attention_with_start_image(tmp_path, monkeypatch):
    client, session = _setup(tmp_path, monkeypatch, InstantJob, client=True)
    start = _start_image(tmp_path)
    response = client.post("/api/h3/tests/auto", json={
        "model": "bench_video", "mode": "ti2v", "seed": 77, "prompt": "sweep",
        "resolution": "1024x1024", "start_image": str(start),
    })
    assert response.status_code == 200, response.text
    assert response.json()["auto"]["total"] == 8

    def finished():
        feed = client.get("/api/h3/tests").json()
        rows = [row for row in feed["rows"] if row["source"] == "Cockpit"]
        done = [row for row in rows if row["status"] == "completed"]
        return feed if len(session.submitted) == 8 and feed.get("active") is None and len(done) == 8 else None

    feed = _wait_for(finished)
    pairs = []
    for settings in session.submitted:
        values = generation_overrides.parse_overrides(settings["overrides"])
        pairs.append((values["memory_profile"], values["attention_mode"]))
        assert settings["image_start"] == os.path.realpath(str(start))
        assert settings["image_prompt_type"] == "S"
        assert settings["prompt"] == "sweep"
        assert settings["resolution"] == "1024x1024"
    expected = [(profile, attention) for profile in (5, 4.5, 4, 0) for attention in ("sdpa", "sage2")]
    assert pairs == expected
    rows = [row for row in feed["rows"] if row["source"] == "Cockpit"]
    assert {(row["profile"], row["attention"]) for row in rows} == set(expected)
    assert {row["resolution"] for row in rows} == {"1024x1024"}


def test_auto_continues_after_generation_failure(tmp_path, monkeypatch):
    calls = {"count": 0}

    def factory(settings):
        calls["count"] += 1
        return InstantJob(settings, success=calls["count"] != 1)

    client, session = _setup(tmp_path, monkeypatch, factory, client=True)
    response = client.post("/api/h3/tests/auto", json={
        "model": "bench_video", "mode": "ti2v", "seed": 5, "prompt": "fail one",
    })
    assert response.status_code == 200, response.text

    def finished():
        feed = client.get("/api/h3/tests").json()
        statuses = [row["status"] for row in feed["rows"] if row["source"] == "Cockpit"]
        if len(session.submitted) == 8 and feed.get("active") is None and len(statuses) == 8:
            return statuses
        return None

    statuses = _wait_for(finished)
    assert sorted(statuses) == ["completed"] * 7 + ["failed"]


def test_auto_cancel_stops_remaining_combinations(tmp_path, monkeypatch):
    jobs = []

    def factory(settings):
        job = SlowJob(settings)
        jobs.append(job)
        return job

    client, session = _setup(tmp_path, monkeypatch, factory, client=True)
    response = client.post("/api/h3/tests/auto", json={
        "model": "bench_video", "mode": "ti2v", "seed": 9, "prompt": "cancel",
    })
    assert response.status_code == 200, response.text

    def running():
        feed = client.get("/api/h3/tests").json()
        active = feed.get("active") or {}
        return feed if session.submitted and (active.get("auto") or {}).get("total") == 8 else None

    feed = _wait_for(running)
    assert feed["active"]["auto"]["current"] == 1
    cancelled = client.post("/api/h3/tests/auto/cancel", json={})
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancellation_requested"

    def stopped():
        feed = client.get("/api/h3/tests").json()
        rows = [row for row in feed["rows"] if row["source"] == "Cockpit"]
        return feed if feed.get("active") is None and rows else None

    feed = _wait_for(stopped)
    assert len(session.submitted) == 1
    assert len(jobs) == 1 and jobs[0].cancelled
    rows = [row for row in feed["rows"] if row["source"] == "Cockpit"]
    assert len(rows) == 1 and rows[0]["status"] == "cancelled"
    time.sleep(0.2)
    assert len(session.submitted) == 1
