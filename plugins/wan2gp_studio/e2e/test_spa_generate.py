"""Browser E2E for the new React SPA Generate screen (Stage 2).

Uses a real uvicorn server (FastAPI mounted at /cockpit/ exactly like WanGP does),
real /api/jobs submission, real SSE /api/jobs/{id}/events streaming from a slow
fake SessionJob and the real MediaIndex for preview refresh — no network mocks.
"""
import copy
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
for _path in (PLUGINS_ROOT, REPO_ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

pytest.importorskip("playwright")

from fastapi import FastAPI  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402
import uvicorn  # noqa: E402

from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402

MODEL_QWEN = "qwen_image_21_turbo_7B"
MODEL_VIDEO = "wan_fake_t2v"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class _SlowJob:
    def __init__(self, settings, image_dir: str, callbacks) -> None:
        self._settings = settings
        self._image_dir = image_dir
        self._callbacks = callbacks
        self._cancel = False
        self._done = threading.Event()
        self._result = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _progress(self, percent: int, phase: str, status: str) -> None:
        if self._callbacks is not None:
            self._callbacks.on_progress(SimpleNamespace(
                progress=percent, phase=phase, status=status,
                current_step=percent // 10, total_steps=10, task_index=1, task_count=1,
            ))

    def _sleep(self, seconds: float) -> bool:
        # Returns True if cancelled during the sleep.
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self._cancel:
                return True
            time.sleep(0.05)
        return self._cancel

    def _run(self) -> None:
        from PIL import Image

        cancelled = self._sleep(0.3)
        if not cancelled:
            self._progress(18, "loading_model", "Loading model weights")
            cancelled = self._sleep(0.45)
        if not cancelled:
            self._progress(55, "denoising", "Denoising step 4 of 10")
            cancelled = self._sleep(0.45)
        if not cancelled:
            self._progress(88, "decoding", "VAE decoding")
            cancelled = self._sleep(0.35)
        if cancelled or self._cancel:
            self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
            self._done.set()
            return

        marker = "".join(ch for ch in str(self._settings.get("prompt", ""))[:20] if ch.isalnum()) or "output"
        filename = f"spa_e2e_{marker}_{int(time.time() * 1000)}.png"
        path = os.path.join(self._image_dir, filename)
        Image.new("RGB", (64, 48), (110, 80, 220)).save(path)
        self._progress(100, "complete", "Completed")
        self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=[path])
        self._done.set()

    def result(self, timeout=None):
        self._done.wait(timeout=timeout or 25)
        return self._result

    def cancel(self):
        self._cancel = True


class _GenSession:
    def __init__(self, root: Path) -> None:
        raw = json.loads((Path(REPO_ROOT) / "defaults" / f"{MODEL_QWEN}.json").read_text(encoding="utf-8"))
        qwen_defaults = copy.deepcopy({k: v for k, v in raw.items() if k != "model"})
        qwen_defaults["model_type"] = MODEL_QWEN
        qwen_defaults["seed"] = -1
        qwen_model = copy.deepcopy(raw["model"])
        qwen_model.update({
            "model_type": MODEL_QWEN,
            "image_outputs": True,
            "flow_shift": True,
            "custom_settings": [{
                "id": "qwen21_kv_cache", "label": "KV Cache", "type": "dropdown", "default": "Disabled",
                "choices": [("Disabled (Slower)", "Disabled"), ("INT8 (Fastest)", "INT8"), ("INT8 in RAM", "INT8_RAM")],
                "info": "Controls KV cache precision.",
            }, {
                "id": "rgba", "label": "RGBA", "type": "dropdown", "default": "Disabled",
                "choices": [("Disabled", "Disabled"), ("Enabled", "Enabled")],
            }],
            "prompt_enhancer_def": {
                "default": "",
                "labels": {"T": "Rewrite text prompt", "TI": "Image edit prompt", "TP": "Photo-only mode"},
            },
            "prompt_enhancer_choices_allowed": ["T", "TI"],
            "sample_solvers": [("FlowMatch Euler", "default"), ("Qwen Image 2.1 Turbo", "qwen21_turbo"), ("Pruna v0.1", "pruna")],
        })
        video_defaults = {
            "model_type": MODEL_VIDEO, "prompt": "A running dog", "negative_prompt": "",
            "resolution": "1280x720", "video_length": 81, "force_fps": "16",
            "num_inference_steps": 20, "guidance_scale": 5.0, "seed": -1, "batch_size": 1,
        }
        video_model = {
            "model_type": MODEL_VIDEO, "name": "Fake Video T2V", "image_outputs": False,
            "flow_shift": True, "guidance_max_phases": 1, "sample_solvers": [("Euler", "euler")],
        }
        self._models = {MODEL_QWEN: qwen_model, MODEL_VIDEO: video_model}
        self._defaults = {MODEL_QWEN: qwen_defaults, MODEL_VIDEO: video_defaults}
        self._metadata = [
            {
                "model_type": MODEL_QWEN, "name": "Qwen Image 2.1 Turbo 7B", "family": "qwen_image", "family_label": "Qwen Image",
                "main_output": ["image"], "outputs": ["image"], "inputs": ["text", "image"],
                "media_inputs": {"image": {"start": True, "reference": True}, "video": {}, "audio": {}},
                "capabilities": {"outputs": ["image"], "lora": False},
                "availability": {"available": True, "status": "available"},
            },
            {
                "model_type": MODEL_VIDEO, "name": "Fake Video T2V", "family": "wan", "family_label": "Wan",
                "main_output": ["video"], "outputs": ["video"], "inputs": ["text", "image"],
                "media_inputs": {"image": {"start": True, "end": True}, "video": {}, "audio": {}},
                "capabilities": {"outputs": ["video"], "lora": False},
                "fps": 16, "frames_minimum": 1, "frames_maximum": 121, "frames_steps": 4,
                "availability": {"available": True, "status": "available"},
            },
        ]
        self._image_dir = str(root / "images")

    def get_model_def(self, model_type):
        model = self._models.get(model_type)
        return copy.deepcopy(model) if model else None

    def get_model_settings(self, model_type, include_selection=False, setting_id=None):
        if setting_id is None:
            return {"model_type": model_type, "settings": [{"id": "preset:test_speed", "type": "preset"}]}
        content = copy.deepcopy(self._defaults[model_type])
        content["num_inference_steps"] = 12
        content["guidance_scale"] = 2.5
        return {"model_type": model_type, "id": setting_id, "type": "preset", "content": content}

    def merge_settings_with_defaults(self, settings):
        merged = copy.deepcopy(self._defaults.get(settings.get("model_type"), {}))
        merged.update(copy.deepcopy(settings))
        return merged

    def list_loras(self, model_type):
        return {"supported": False, "loras": [], "count": 0}

    def list_model_metadata(self, include_availability=False, model_type=None, limit=None, **kwargs):
        items = [copy.deepcopy(m) for m in self._metadata if model_type is None or m["model_type"] == model_type]
        return items[:limit] if limit else items

    def get_model_metadata(self, model_type, include_availability=False):
        found = self.list_model_metadata(model_type=model_type)
        return found[0] if found else None

    def get_model_selection_metadata(self, model_type):
        return {}

    def get_model_schema(self, model_type):
        meta = copy.deepcopy(self.list_model_metadata(model_type=model_type)[0])
        meta.update({"fps": meta.get("fps"), "frames_minimum": meta.get("frames_minimum"),
                     "frames_steps": meta.get("frames_steps"), "frames_maximum": meta.get("frames_maximum")})
        return {"metadata": meta}

    def get_default_settings(self, model_type):
        return copy.deepcopy(self._defaults[model_type])

    def submit_task(self, settings, callbacks=None):
        return _SlowJob(settings, self._image_dir, callbacks)


@pytest.fixture(scope="module")
def spa_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-stage2")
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
        [("1024x1024", "1024x1024"), ("832x1216", "832x1216"), ("1280x720", "1280x720"), ("720x1280", "720x1280")],
        current or "1024x1024",
    )
    session = _GenSession(root)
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
    yield f"http://127.0.0.1:{port}", root
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def spa_browser():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def test_generate_stage2_end_to_end(spa_server_url, spa_browser, tmp_path):
    base_url, server_root = spa_server_url
    context = spa_browser.new_context(viewport={"width": 1600, "height": 1000})
    page = context.new_page()
    page_errors: list[str] = []
    root_api_requests: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_request(req):
        if "/cockpit/api/" not in req.url and req.url.startswith(base_url + "/api/"):
            root_api_requests.append(req.url)

    page.on("request", on_request)
    page.add_init_script("localStorage.clear()")

    try:
        page.goto(f"{base_url}/cockpit/#/generate")
        expect(page.get_by_test_id("generate-view")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_QWEN, timeout=15000)
        expect(page.get_by_test_id("parameter-form")).to_be_visible()
        expect(page.get_by_role("textbox", name="Advanced JSON (full settings)")).to_have_count(1)
        page.set_viewport_size({"width": 320, "height": 700})
        page.wait_for_function("() => { const main = document.querySelector('main'); return main.scrollWidth <= main.clientWidth; }")
        page.get_by_role("button", name="View results").click()
        expect(page.get_by_test_id("preview-panel")).to_be_focused()
        page.get_by_role("button", name="Back to prompt").click()
        expect(page.get_by_test_id("generate-prompt")).to_be_focused()
        page.set_viewport_size({"width": 1600, "height": 1000})
        page.get_by_role("button", name="Collapse groups").click()
        expect(page.locator(".pf-group details[open]")).to_have_count(0)
        page.get_by_role("button", name="Expand groups").click()
        expect(page.locator(".pf-group details[open]").first).to_be_visible()

        # 1. Real native_settings rendered from backend (custom dropdowns, enhancer, resolution).
        kv_field = page.locator('[data-field="qwen21_kv_cache"]')
        expect(kv_field.locator("select")).to_be_visible()
        expect(page.locator('[data-field="rgba"] select')).to_be_visible()
        expect(page.locator('[data-field="prompt_enhancer"] select')).to_be_visible()
        expect(page.locator('[data-field="resolution"] select')).to_be_visible()
        expect(page.locator('[data-field="resolution"] select option[value="832x1216"]')).to_be_attached()

        # 2. Change custom param -> Modified badge and settings.custom_settings write.
        kv_field.locator("select").select_option("INT8")
        expect(kv_field).to_have_attribute("data-status", "modified")
        expect(kv_field.get_by_text("Modified", exact=True)).to_be_visible()
        current_json = lambda: json.loads(page.get_by_test_id("generate-settings-json").input_value())
        assert current_json()["custom_settings"]["qwen21_kv_cache"] == "INT8"

        # Numeric field validation: invalid text never reaches settings, inline error shows.
        steps_input = page.locator('[data-field="num_inference_steps"] input[type="number"]')
        steps_input.click()
        steps_input.fill("0")  # below min=1 declared in extra_settings (native min=1)
        expect(page.locator('[data-field="num_inference_steps"]')).to_have_attribute("data-status", "default")
        expect(page.locator('[data-field="num_inference_steps"] .pf-error')).to_be_visible()
        # Restore valid value 10 via keyboard and commit
        steps_input.fill("10")
        steps_input.press("Tab")
        expect(page.locator('[data-field="num_inference_steps"]')).to_have_attribute("data-status", "modified")
        assert current_json()["num_inference_steps"] == 10

        # Prompt sync + enhancer gear focuses enhancer select.
        page.get_by_test_id("generate-prompt").fill("A scenic mountain cabin at dusk, golden hour")
        assert current_json()["prompt"] == "A scenic mountain cabin at dusk, golden hour"
        page.locator('[data-action="focus-enhancer"]').click()
        page.wait_for_function(
            "document.querySelector('[data-field=\"prompt_enhancer\"]').contains(document.activeElement)"
        )

        # JSON syntax error keeps settings untouched and shows position/message.
        json_box = page.get_by_test_id("generate-settings-json")
        json_box.click()
        json_box.fill('{"broken": ')
        page.get_by_test_id("apply-json").click()
        expect(page.get_by_test_id("json-error")).to_contain_text("Invalid JSON")
        # Form settings were not touched by the rejected JSON.
        expect(page.locator('[data-field="qwen21_kv_cache"] select')).to_have_value("INT8")
        page.get_by_test_id("reload-json").click()
        page.get_by_role("dialog").get_by_role("button", name="Discard edits").click()
        expect(page.get_by_test_id("json-error")).not_to_be_visible()

        # Valid JSON carrying unknown keys + studio_pose_camera.
        edited = current_json()
        assert edited.get("prompt") == "A scenic mountain cabin at dusk, golden hour"  # prior settings intact
        edited["foreign_custom_key"] = "keep-me"
        edited["studio_pose_camera"] = {"pose": "wave"}
        json_box.click()
        json_box.fill(json.dumps(edited, indent=2))
        page.get_by_test_id("apply-json").click()
        expect(page.locator('[data-unsupported="foreign_custom_key"]')).to_be_visible()
        expect(page.locator('[data-unsupported="foreign_custom_key"] .pf-badge')).to_have_text("Not supported")
        expect(page.get_by_test_id("json-unknown-count")).to_contain_text("2 keys outside")

        # Preset applies only changed keys and offers Undo.
        page.get_by_test_id("preset-select").select_option("preset:test_speed")
        page.get_by_test_id("load-preset").click()
        expect(page.get_by_test_id("generate-notice")).to_contain_text("Preset applied")
        assert current_json()["num_inference_steps"] == 12
        assert current_json()["prompt"] == "A scenic mountain cabin at dusk, golden hour"
        expect(page.locator('[data-field="num_inference_steps"]')).to_have_attribute("data-status", "modified")

        # 3. Switch to video model -> unknown keys preserved with Not supported badges -> switch back.
        page.get_by_test_id("model-picker-card").click()
        page.get_by_test_id("model-search").fill("wan_fake")
        page.locator(f'[data-model="{MODEL_VIDEO}"]').click()
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_VIDEO, timeout=10000)
        expect(page.locator('[data-field="video_length"]')).to_be_attached(timeout=10000)
        expand_groups = page.get_by_role("button", name="Expand groups")
        if expand_groups.count():
            expand_groups.click()
        expect(page.locator('[data-field="video_length"]')).to_be_visible()
        expect(page.locator('[data-field="force_fps"]')).to_be_visible()
        expect(page.locator('[data-unsupported="foreign_custom_key"]')).to_be_visible()
        expect(page.locator('[data-unsupported="custom_settings.qwen21_kv_cache"]')).to_be_visible()
        switched_json = current_json()
        assert switched_json["foreign_custom_key"] == "keep-me"
        assert switched_json["studio_pose_camera"] == {"pose": "wave"}
        assert switched_json["video_length"] == 81

        # Back to Qwen: custom value survives, qwen21_kv_cache supported again.
        page.get_by_test_id("model-picker-card").click()
        page.get_by_test_id("model-search").fill("qwen_image_21_turbo")
        page.locator(f'[data-model="{MODEL_QWEN}"]').click()
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_QWEN, timeout=10000)
        expect(page.locator('[data-field="qwen21_kv_cache"]')).to_have_attribute("data-status", "modified")
        expect(page.locator('[data-field="qwen21_kv_cache"] select')).to_have_value("INT8")
        assert current_json()["foreign_custom_key"] == "keep-me"

        # Reset field resets only that field; Reset all keeps unknown keys & studio_pose_camera.
        page.locator('[data-field="qwen21_kv_cache"] [data-action="reset-field"]').click()
        expect(page.locator('[data-field="qwen21_kv_cache"] select')).to_have_value("Disabled")
        expect(page.locator('[data-field="qwen21_kv_cache"]')).to_have_attribute("data-status", "default")
        assert current_json()["foreign_custom_key"] == "keep-me"

        before_reset = current_json()
        reset_all = page.locator(".inspector-footer").get_by_role("button", name="Reset all to defaults", exact=True)
        reset_all.click()
        page.get_by_role("button", name="Undo reset").click()
        assert current_json() == before_reset
        reset_all.click()
        after_reset = current_json()
        assert after_reset["num_inference_steps"] == 8  # back to factory default
        assert after_reset["foreign_custom_key"] == "keep-me"
        assert after_reset["studio_pose_camera"] == {"pose": "wave"}

        # 4. Media slot upload: real POST /api/media/upload and image_refs path array.
        png_path = tmp_path / "reference_still.png"
        from PIL import Image
        Image.new("RGB", (32, 32), (20, 160, 90)).save(png_path)
        page.locator('input[type="file"][data-slot-input="image_refs"]').set_input_files(str(png_path))
        expect(page.locator('[data-slot="image_refs"] .media-ref-chip')).to_have_count(1, timeout=10000)
        refs = current_json()["image_refs"]
        assert isinstance(refs, list) and len(refs) == 1 and refs[0].endswith(".png")

        # 5. Run -> real POST /api/jobs -> live SSE progress -> complete -> preview refresh.
        page.get_by_test_id("generate-prompt").fill("stage2e2ebrightfox")
        page.get_by_test_id("generate-run").click()
        monitor = page.get_by_test_id("generate-active-jobs")
        expect(monitor.locator('[data-testid="job-mini-card"]').first).to_be_visible()
        # Catch a live in-flight progress state before completion.
        page.wait_for_function(
            """() => {
                const card = document.querySelector('[data-testid="generate-active-jobs"] [data-testid="job-mini-card"]');
                if (!card) return false;
                const st = card.getAttribute('data-job-status');
                return st === 'running' || card.textContent.includes('Denoising') || card.textContent.includes('Loading');
            }""",
            timeout=10000,
        )
        # Wait for completion in mini card and active counter returning to 0.
        expect(monitor.locator('[data-job-status="completed"]').first).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("active-jobs-count")).to_have_text("0")

        # Preview refreshed via invalidated query and serves real image bytes.
        thumb = page.locator('.preview-thumb[title*="stage2e2ebrightfox"]').first
        expect(thumb).to_be_visible(timeout=10000)
        thumb.click()
        expect(page.locator(".preview-meta-row")).to_contain_text("stage2e2ebrightfox")
        page.wait_for_function(
            """() => {
                const img = document.querySelector('[data-testid="preview-media-image"]');
                return img && img.complete && img.naturalWidth > 0;
            }""",
            timeout=10000,
        )

        # 6. Cancel flow: second job cancelled through real /api/jobs/{id}/cancel + SSE.
        page.get_by_test_id("generate-prompt").fill("jobtocancelsoon")
        page.get_by_test_id("generate-run").click()
        cancel_btn = monitor.locator('[data-action="cancel-job"]').first
        expect(cancel_btn).to_be_visible(timeout=10000)
        page.wait_for_timeout(500)  # allow session_job admission on server
        cancel_btn.click()
        page.get_by_role("dialog").get_by_role("button", name="Cancel job").click()
        expect(monitor.locator('[data-job-status="cancelled"]').first).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("active-jobs-count")).to_have_text("0")

        page.screenshot(path=str(Path("docs/architecture/stage2-generate-e2e.png").resolve()), full_page=False)
        assert page_errors == [], f"Page errors: {page_errors}"
        assert root_api_requests == [], f"Requests went to root /api instead of /cockpit/api: {root_api_requests}"
    finally:
        context.close()
