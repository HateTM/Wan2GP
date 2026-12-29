"""Browser E2E for Scene Studio: lazy iframe page, prompt generation and handoff to Generate."""
import os
import sys
import threading
import time
from pathlib import Path

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

pytest.importorskip("playwright")

from fastapi import FastAPI  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402
import uvicorn  # noqa: E402

from test_spa_generate import _GenSession, _free_port  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402

MODEL_H3 = "fake_h3_ref2va"
SCENE_STUDIO_FRAME = '[data-testid="scene-studio-frame"]'


class _SceneSession(_GenSession):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self._models[MODEL_H3] = {
            "model_type": MODEL_H3,
            "name": "Fake H3 Ref2VA",
            "architecture": "minimax_h3_ref2va_pruned",
            "image_outputs": False,
            "flow_shift": True,
            "guidance_max_phases": 1,
            "sample_solvers": [("Euler", "euler")],
        }
        self._defaults[MODEL_H3] = {
            "model_type": MODEL_H3,
            "prompt": "",
            "negative_prompt": "",
            "resolution": "768x1280",
            "video_length": 81,
            "num_inference_steps": 8,
            "guidance_scale": 1.0,
            "seed": -1,
            "batch_size": 1,
        }
        self._metadata.append({
            "model_type": MODEL_H3,
            "name": "Fake H3 Ref2VA",
            "family": "minimax_h3",
            "family_label": "MiniMax H3",
            "architecture": "minimax_h3_ref2va_pruned",
            "main_output": ["video"],
            "outputs": ["video"],
            "inputs": ["text", "image"],
            "media_inputs": {"image": {"reference": True}, "video": {}, "audio": {}},
            "capabilities": {"outputs": ["video"], "lora": False},
            "fps": 24,
            "frames_minimum": 1,
            "frames_maximum": 121,
            "frames_steps": 4,
            "availability": {"available": True, "status": "available"},
        })


@pytest.fixture(scope="module")
def scene_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-scene-studio")
    for sub in ("images", "videos", "audio"):
        (root / sub).mkdir()
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(root / "images"),
        "save_path": str(root / "videos"),
        "audio_save_path": str(root / "audio"),
        "workspaces_dir": str(root / "workspaces"),
    }
    plugin.get_resolution_choices = lambda current, md=None: ([("768x1280", "768x1280")], current or "768x1280")
    session = _SceneSession(root)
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
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def scene_browser():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def test_scene_studio_prompt_handoff(scene_server_url, scene_browser):
    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.add_init_script("localStorage.clear()")
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-view")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-target")).to_contain_text("Fake H3 Ref2VA", timeout=15000)
        frame = page.frame_locator(SCENE_STUDIO_FRAME)
        expect(frame.locator("h1")).to_have_text("H3 Scene Studio", timeout=15000)

        frame.locator("#go").click()
        page.wait_for_function(
            """() => {
                const frame = document.querySelector('[data-testid="scene-studio-frame"]');
                const out = frame && frame.contentDocument && frame.contentDocument.getElementById("out");
                return Boolean(out && out.value && out.value !== "Hit New scene.");
            }""",
            timeout=15000,
        )
        prompt = page.evaluate(
            """() => document.querySelector('[data-testid="scene-studio-frame"]').contentDocument.getElementById("out").value"""
        )
        assert "subject_definitions:" in prompt

        page.get_by_test_id("scene-studio-send").click()
        expect(page).to_have_url(f"{scene_server_url}/cockpit/#/generate", timeout=10000)
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_H3, timeout=20000)
        expect(page.get_by_test_id("generate-prompt")).to_have_value(prompt, timeout=15000)
        expect(page.get_by_test_id("prompt-open-scene-studio")).to_be_visible()
        assert not page_errors
    finally:
        context.close()
