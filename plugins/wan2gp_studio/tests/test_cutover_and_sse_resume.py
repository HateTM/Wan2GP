"""Stage 7 tests: version sync, /studio/legacy/ fallback, SSE Last-Event-ID resume with disconnect."""
import json
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import uvicorn
from fastapi import FastAPI

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
for entry in (PLUGIN_DIR, PLUGINS_ROOT, REPO_ROOT):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402


def _free_port() -> int:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class _EventJob:
    """Job emitting 8 distinct progress callbacks (~1.3 s) then writing a tiny PNG."""

    def __init__(self, settings, image_dir, callbacks):
        self._settings = settings
        self._image_dir = image_dir
        self._callbacks = callbacks
        self._cancel = False
        self._done = threading.Event()
        self._result = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def done(self):
        return self._done.is_set()

    def _run(self):
        for i in range(1, 9):
            end = time.monotonic() + 0.16
            while time.monotonic() < end:
                if self._cancel:
                    break
                time.sleep(0.02)
            if self._cancel:
                self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
                self._done.set()
                return
            if self._callbacks is not None:
                self._callbacks.on_progress(SimpleNamespace(
                    progress=i * 11,
                    phase="denoising",
                    status=f"step {i} of 8",
                    current_step=i,
                    total_steps=8,
                    task_index=1,
                    task_count=1,
                ))
        from PIL import Image
        path = os.path.join(self._image_dir, f"sse_job_{int(time.time() * 1000)}.png")
        Image.new("RGB", (24, 24), (30, 90, 160)).save(path)
        self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=[path])
        self._done.set()

    def result(self, timeout=None):
        self._done.wait(timeout=timeout or 20)
        return self._result

    def cancel(self):
        self._cancel = True


class _SseSession:
    def __init__(self, root: Path):
        self._image_dir = str(root / "images")
        self._root = root

    def get_model_def(self, model_type):
        return {"model_type": model_type, "image_outputs": True}

    def get_default_settings(self, model_type):
        return {"model_type": model_type, "resolution": "1024x1024", "num_inference_steps": 4}

    def list_model_metadata(self, **kwargs):
        return [{"model_type": "fake_svg_model", "name": "Fake", "main_output": ["image"]}]

    def submit_task(self, settings, callbacks=None):
        return _EventJob(settings, self._image_dir, callbacks)


@pytest.fixture(scope="module")
def sse_server(tmp_path_factory):
    root = tmp_path_factory.mktemp("stage7-sse")
    (root / "images").mkdir()
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(root / "images"),
        "save_path": str(root / "videos"),
        "audio_save_path": str(root / "audio"),
        "workspaces_dir": str(root / "workspaces"),
    }
    plugin.get_resolution_choices = lambda current, md=None: ([("1024x1024", "1024x1024")], current or "1024x1024")
    session = _SseSession(root)
    plugin._get_session = lambda: session
    monkey_env = dict(os.environ)
    os.environ["STUDIO_PLUGINS_ROOT"] = str(root / "plugins-empty")

    outer = FastAPI()
    outer.mount("/studio", plugin.create_web_app())
    config = uvicorn.Config(outer, host="127.0.0.1", port=_free_port(), log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    assert server.started
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}", root
    server.should_exit = True
    thread.join(timeout=10)
    if "STUDIO_PLUGINS_ROOT" in monkey_env:
        os.environ["STUDIO_PLUGINS_ROOT"] = monkey_env["STUDIO_PLUGINS_ROOT"]
    else:
        os.environ.pop("STUDIO_PLUGINS_ROOT", None)


def _parse_sse_block(block: str) -> dict | None:
    event_name = "message"
    data_lines: list[str] = []
    event_id: int | None = None
    for line in block.splitlines():
        if line.startswith("id:"):
            try:
                event_id = int(line[3:].strip())
            except ValueError:
                event_id = None
        elif line.startswith("event:"):
            event_name = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    if event_id is None and event_name == "message" and not data_lines:
        return None
    return {"id": event_id, "event": event_name, "data": "\n".join(data_lines)}


def _read_stream_until(base_url: str, path: str, *, headers: dict | None = None, stop_after_events: int | None = None) -> list[dict]:
    """Read SSE over a real TCP socket; break out early to drop the connection mid-stream."""
    blocks: list[dict] = []
    with httpx.Client(timeout=httpx.Timeout(30.0, read=20.0)) as client:
        with client.stream("GET", f"{base_url}{path}", headers=headers) as resp:
            assert resp.status_code == 200
            buf: list[str] = []
            for line in resp.iter_lines():
                if line == "":
                    parsed = _parse_sse_block("\n".join(buf)) if buf else None
                    buf = []
                    if parsed is not None:
                        blocks.append(parsed)
                        if stop_after_events is not None and len(blocks) >= stop_after_events:
                            break  # context manager exit closes the TCP connection mid-run
                    continue
                if line.startswith(":"):
                    continue
                buf.append(line)
            # flush trailing block if any
            if buf:
                parsed = _parse_sse_block("\n".join(buf))
                if parsed is not None:
                    blocks.append(parsed)
    return blocks


def _wait_done(base_url: str, poll_path: str, timeout: float = 15.0) -> dict:
    deadline = time.time() + timeout
    last: dict = {}
    with httpx.Client(timeout=10.0) as client:
        while time.time() < deadline:
            last = client.get(f"{base_url}{poll_path}").json()
            if last.get("status") in ("completed", "failed", "cancelled"):
                return last
            time.sleep(0.1)
    raise AssertionError(f"Did not finish in time: {last}")


def test_cutover_version_and_legacy_fallback(sse_server):
    base_url, _ = sse_server
    with httpx.Client(timeout=10.0) as client:
        health = client.get(f"{base_url}/studio/api/health").json()
        info = json.loads((Path(PLUGIN_DIR) / "plugin_info.json").read_text(encoding="utf-8"))
        assert info["version"] == "2.0.0"
        assert health["version"] == "2.0.0"

        spa = client.get(f"{base_url}/studio/")
        assert spa.status_code == 200 and '<div id="root"></div>' in spa.text

        legacy = client.get(f"{base_url}/studio/legacy/")
        assert legacy.status_code == 200
        assert '<base href="/studio/">' in legacy.text
        assert '<span class="user-button">2.0.0</span>' in legacy.text

        legacy_css = client.get(f"{base_url}/studio/assets/studio.css")
        assert legacy_css.status_code == 200 and "css" in legacy_css.headers.get("content-type", "")

        missing = client.get(f"{base_url}/studio/assets/definitely_missing_asset.js")
        assert missing.status_code == 404

        traversal = client.get(f"{base_url}/studio/assets/..%2F..%2Fplugin.py")
        assert traversal.status_code in (404, 400)


def test_jobs_sse_disconnect_and_last_event_id_resume(sse_server):
    base_url, _ = sse_server
    with httpx.Client(timeout=10.0) as client:
        job_id = client.post(f"{base_url}/studio/api/jobs", json={"settings": {"model_type": "fake_svg_model", "prompt": "sse resume"}}).json()["job_id"]
        path = f"/studio/api/jobs/{job_id}/events"

    # Read first 3 events then drop TCP connection mid-run.
    head = _read_stream_until(base_url, path, stop_after_events=3)
    assert len(head) == 3
    assert all(e["id"] is not None for e in head)
    last_seen_id = head[-1]["id"]
    assert last_seen_id is not None

    # Reconnect while job may still be running or after completion using Last-Event-ID header.
    final_snap = _wait_done(base_url, f"/studio/api/jobs/{job_id}")
    assert final_snap["status"] == "completed"
    tail = _read_stream_until(base_url, path, headers={"Last-Event-ID": str(last_seen_id)})
    tail_ids = [e["id"] for e in tail if e["id"] is not None]
    assert all(eid > last_seen_id for eid in tail_ids), f"Saw id <= cursor: {tail_ids}"
    assert len(tail_ids) == len(set(tail_ids)), "Duplicate event ids after Last-Event-ID resume"
    assert [e["event"] for e in tail].count("end") == 1

    # Union of head + tail must equal the full non-resumed stream (no gaps, no duplicates).
    full = _read_stream_until(base_url, path, headers={"Last-Event-ID": "0"})
    full_ids = [e["id"] for e in full if e["id"] is not None]
    combined = [e["id"] for e in head if e["id"] is not None] + tail_ids
    assert set(combined) == set(full_ids)
    assert len(combined) == len(full_ids)
    assert [e["event"] for e in full].count("end") == 1

    # Also verify ?cursor= parity on completed job.
    via_query = _read_stream_until(base_url, f"{path}?cursor={last_seen_id}")
    assert [e["id"] for e in via_query if e["id"] is not None] == tail_ids
    assert via_query[-1]["event"] == "end"


def test_graph_run_sse_disconnect_and_resume(sse_server):
    base_url, _ = sse_server
    graph = {
        "schema": "wan2gp-studio-graph",
        "version": 1,
        "name": "SSE resume graph",
        "nodes": [
            {"id": "g1", "type": "generate_image", "title": "Gen1", "enabled": True, "position": {"x": 0, "y": 0}, "params": {"model_type": "fake_svg_model", "prompt": "first stage node"}},
            {"id": "g2", "type": "generate_image", "title": "Gen2", "enabled": True, "position": {"x": 300, "y": 0}, "params": {"model_type": "fake_svg_model", "prompt": "second stage node"}},
        ],
        "edges": [],
    }
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(f"{base_url}/studio/api/graph/runs", json={"graph": graph})
        assert resp.status_code == 200, resp.text
        run_id = resp.json()["run_id"]

    path = f"/studio/api/graph/runs/{run_id}/events"
    head = _read_stream_until(base_url, path, stop_after_events=3)
    assert len(head) == 3
    last_seen_id = head[-1]["id"]
    assert isinstance(last_seen_id, int)

    snap = _wait_done(base_url, f"/studio/api/graph/runs/{run_id}", timeout=25.0)
    assert snap["status"] == "completed"

    tail = _read_stream_until(base_url, path, headers={"Last-Event-ID": str(last_seen_id)})
    tail_ids = [e["id"] for e in tail if e["id"] is not None]
    assert all(eid > last_seen_id for eid in tail_ids)
    assert len(tail_ids) == len(set(tail_ids))
    assert sum(1 for e in tail if e["event"] == "end") == 1

    full = _read_stream_until(base_url, f"{path}?cursor=0")
    full_ids = [e["id"] for e in full if e["id"] is not None]
    combined = [e["id"] for e in head if e["id"] is not None] + tail_ids
    assert set(combined) == set(full_ids)
    assert len(combined) == len(full_ids)
    assert sum(1 for e in full if e["event"] == "end") == 1
