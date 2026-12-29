"""Browser E2E for the 3D Pose & Camera module (Stage 3).

Real uvicorn + real WebGL (Chrome/SwiftShader or GPU) + real PNG render upload to
/api/media/upload + real /api/jobs submission, persistence and /api/jobs/{id}/repeat.
"""
import copy
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_generate import _GenSession, _SlowJob, _free_port, MODEL_QWEN, MODEL_VIDEO  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402
from fastapi import FastAPI  # noqa: E402
import uvicorn  # noqa: E402

from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402


class _PoseSession(_GenSession):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.submitted: list[dict] = []
        # Qwen-style image model with raw "V" Control Image mode (no re-extraction).
        self._models[MODEL_QWEN]["image_prompt_types_allowed"] = "SE"
        self._models[MODEL_QWEN]["guide_preprocessing"] = {
            "selection": ["", "PV", "DV", "V"],
            "labels": {"V": "Control Image"},
        }
        # Video model with only pose/depth re-extraction preprocessing.
        self._models[MODEL_VIDEO]["guide_preprocessing"] = {"selection": ["", "PV", "DV"]}
        self._metadata[0]["inputs"] = ["text", "image"]
        self._metadata[1]["guide_preprocessing"] = {"selection": ["", "PV", "DV"]}

    def submit_task(self, settings, callbacks=None):
        self.submitted.append(copy.deepcopy(settings))
        return _SlowJob(settings, self._image_dir, callbacks)


@pytest.fixture(scope="module")
def pose_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-stage3-pose")
    for sub in ("images", "videos", "audio"):
        (root / sub).mkdir()
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(root / "images"),
        "save_path": str(root / "videos"),
        "audio_save_path": str(root / "audio"),
        "workspaces_dir": str(root / "workspaces"),
    }
    plugin.get_resolution_choices = lambda current, md=None: (
        [("1024x1024", "1024x1024"), ("832x1216", "832x1216")],
        current or "1024x1024",
    )
    session = _PoseSession(root)
    plugin._get_session = lambda: session

    outer = FastAPI()
    outer.mount("/cockpit", plugin.create_web_app())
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
    yield f"http://127.0.0.1:{port}", root, session
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def pose_browser():
    with sync_playwright() as p:
        args = {"headless": True}
        try:
            browser = p.chromium.launch(**args)
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def _current_json(page):
    return json.loads(page.get_by_test_id("generate-settings-json").input_value())


def test_pose_camera_stage3_end_to_end(pose_server_url, pose_browser):
    base_url, server_root, session = pose_server_url
    context = pose_browser.new_context(viewport={"width": 1600, "height": 1000})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    try:
        page.goto(f"{base_url}/cockpit/#/generate")
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_QWEN, timeout=15000)

        # Slot Pose button opens modal; lazy chunk downloads here (not on cold start).
        page.locator('[data-slot-pose="image_start"]').click()
        modal = page.get_by_test_id("pose-modal")
        expect(modal).to_be_visible(timeout=20000)
        expect(page.get_by_test_id("pose-apply-mode")).to_have_value("image_start")
        page.get_by_test_id("pose-apply-mode").select_option("image_guide")
        expect(page.get_by_test_id("pose-apply-mode")).to_have_value("image_guide")
        # Canvas is mounted while modal is open.
        expect(page.locator('[data-testid="pose-viewport"] canvas')).to_have_count(1)
        # pose_targets came from backend: all three modes exist for this model.
        options = page.get_by_test_id("pose-apply-mode").locator("option").evaluate_all("els => els.map(e => e.value)")
        assert "image_start" in options and "image_guide" in options and "image_refs" in options

        # Switch to depth map kind and apply a pose preset + camera preset, then change slider.
        page.locator('[data-map-kind="pose"]').click()
        page.locator('[data-pose-preset="raised-arm"]').click()
        page.get_by_test_id("pose-joint-select").select_option("elbowL")
        page.get_by_test_id("pose-joint-x").fill("-75")
        expected_elbow = -75
        page.get_by_test_id("pose-tab-camera").click()
        page.locator('[data-camera-preset="threeQuarter"]').click()
        page.get_by_test_id("pose-fov").fill("52")

        # Apply -> renders offscreen via WebGLRenderTarget, uploads PNG, writes image_guide + studio_pose_camera.
        page.get_by_test_id("pose-apply").click()
        expect(modal).to_be_hidden(timeout=30000)
        applied = _current_json(page)
        assert isinstance(applied.get("image_guide"), str) and applied["image_guide"].endswith(".png")
        assert Path(applied["image_guide"]).exists()
        pose_cam = applied.get("studio_pose_camera")
        assert isinstance(pose_cam, dict) and pose_cam["version"] == 1
        assert pose_cam["mapKind"] == "pose" and pose_cam["palette"] == "openpose-coco"
        assert pose_cam["joints"]["elbowL"]["x"] == expected_elbow
        assert pose_cam["camera"]["fov"] == 52
        assert pose_cam["rendered"]["path"] == applied["image_guide"]
        # video_prompt_type switched to raw "V" so core skips DWPose re-extraction.
        assert "V" in applied.get("video_prompt_type", "V") and "P" not in applied["video_prompt_type"]

        # Close-time WebGL cleanup: no canvas left in DOM and context loss reported.
        page.wait_for_timeout(300)
        assert page.locator('[data-testid="pose-viewport"] canvas').count() == 0
        diag_closed = page.evaluate("window.__studioPoseDiagnostics")
        assert diag_closed and diag_closed["activeCanvases"] == 0
        assert diag_closed["lastContextLost"] is True

        # Reopen restores camera and joint angles from studio_pose_camera.
        page.get_by_test_id("open-pose-general").click()
        expect(page.get_by_test_id("pose-modal")).to_be_visible(timeout=20000)
        expect(page.locator('[data-map-kind="pose"]')).to_have_attribute("aria-pressed", "true")
        page.get_by_test_id("pose-joint-select").select_option("elbowL")
        expect(page.get_by_test_id("pose-joint-x")).to_have_value(str(expected_elbow))
        page.get_by_test_id("pose-tab-camera").click()
        expect(page.get_by_test_id("pose-fov")).to_have_value("52")
        page.get_by_test_id("pose-close").click()
        expect(page.get_by_test_id("pose-modal")).to_be_hidden()

        # Run -> completes -> Repeat preserves studio_pose_camera in stored settings.
        page.get_by_test_id("generate-prompt").fill("posecamerasubmit")
        page.get_by_test_id("generate-run").click()
        expect(page.locator('[data-job-status="completed"]').first).to_be_visible(timeout=20000)
        page.wait_for_function("() => document.querySelector('[data-testid=\"active-jobs-count\"]').textContent === '0'", timeout=15000)
        assert session.submitted, "submit_task never called"
        first_job_settings = session.submitted[-1]
        assert "studio_pose_camera" not in first_job_settings
        assert first_job_settings["image_guide"] == applied["image_guide"]

        # Find completed job id via server jobs list or history.
        import httpx
        jobs_resp = httpx.get(f"{base_url}/cockpit/api/jobs", timeout=10).json()
        job_items = jobs_resp if isinstance(jobs_resp, list) else jobs_resp.get("items") or jobs_resp.get("jobs") or []
        completed = [j for j in job_items if j.get("status") == "completed"]
        assert completed, f"No completed jobs in {jobs_resp}"
        job_id = completed[0]["id"]
        rep = httpx.post(f"{base_url}/cockpit/api/jobs/{job_id}/repeat", timeout=15)
        assert rep.status_code == 200, rep.text
        new_job_id = rep.json().get("job_id") or rep.json().get("id")
        assert new_job_id and new_job_id != job_id
        deadline = time.time() + 20
        new_snap = {}
        while time.time() < deadline:
            snap = httpx.get(f"{base_url}/cockpit/api/jobs/{new_job_id}", timeout=10).json()
            if snap.get("status") in ("completed", "failed", "cancelled"):
                new_snap = snap
                break
            time.sleep(0.2)
        assert new_snap.get("status") == "completed", new_snap
        assert new_snap["settings"]["studio_pose_camera"]["joints"]["elbowL"]["x"] == expected_elbow

        # 10 open/close cycles must not grow live WebGL geometries/textures and must unmount canvases.
        open_geometries: list[int] = []
        for _ in range(10):
            page.get_by_test_id("open-pose-general").click()
            expect(page.get_by_test_id("pose-modal")).to_be_visible(timeout=20000)
            expect(page.locator('[data-testid="pose-viewport"] canvas')).to_have_count(1)
            page.wait_for_timeout(120)
            open_geometries.append(page.evaluate("window.__studioPoseDiagnostics?.geometries || 0"))
            page.get_by_test_id("pose-close").click()
            expect(page.get_by_test_id("pose-modal")).to_be_hidden()
            page.wait_for_timeout(120)
            assert page.locator('[data-testid="pose-viewport"] canvas').count() == 0

        page.wait_for_timeout(300)
        diag_after = page.evaluate("window.__studioPoseDiagnostics")
        assert diag_after["activeCanvases"] == 0
        assert diag_after["mounts"] >= 11 and diag_after["unmounts"] >= 11
        # After unmount, geometries and textures are released (small residual baseline tolerated).
        assert diag_after["geometries"] <= 8, f"Leaked geometries: {diag_after}, open={open_geometries}"
        assert diag_after["textures"] <= 4, f"Leaked textures: {diag_after}"

        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()
