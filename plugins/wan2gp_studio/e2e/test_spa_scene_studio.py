"""Browser E2E for Scene Studio: native UI, server saves and handoff to Generate."""
import os
import re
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

from test_spa_generate import MODEL_QWEN, MODEL_VIDEO, _GenSession, _free_port  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402

MODEL_H3 = "fake_h3_ref2va"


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
            "base_model_type": "minimax_h3_ref2va_pruned",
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
        "enhancer_enabled": 1,
    }
    plugin.get_resolution_choices = lambda current, md=None: ([("768x1280", "768x1280")], current or "768x1280")
    plugin.get_model_def = lambda model_type: (
        {
            "model_type": model_type,
            "audio_only": False,
            "image_prompt_types_allowed": "S",
            "prompt_enhancer_def": {"selection": ["T", "TI", "T1", "TI1"]},
        }
        if model_type == MODEL_H3
        else None
    )
    plugin.get_prompt_enhancer_choices = lambda model_def, **kwargs: (
        [("Текст", "T"), ("Текст + изображение", "TI")],
        "T",
        None,
    )
    plugin.enhance_prompt = (
        lambda state, prompt, alt_prompt, mode, *args, **kwargs: (
            f"ENHANCED STORYBOARD: {prompt}",
            "",
            f"ENHANCED STORYBOARD: {prompt}",
        )
    )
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
        shell = page.get_by_test_id("scene-studio-shell")
        expect(shell).to_be_visible(timeout=15000)
        expect(shell.locator("h1")).to_have_text("H3 Scene Studio", timeout=15000)

        page.get_by_test_id("scene-studio-action-go").click()
        prompt_box = page.get_by_test_id("scene-studio-prompt")
        expect(prompt_box).not_to_have_value("Hit New scene.", timeout=15000)
        prompt = prompt_box.input_value()
        assert "subject_definitions:" in prompt

        # Saved prompts live on the Cockpit backend, not in browser localStorage.
        page.get_by_test_id("scene-studio-save-prompt").click()
        expect(page.get_by_test_id("scene-studio-save-row")).to_have_count(1, timeout=10000)
        page.get_by_test_id("scene-studio-action-qReset").click()
        expect(prompt_box).to_have_value("Hit New scene.", timeout=10000)
        page.get_by_test_id("scene-studio-save-load").first.click()
        expect(prompt_box).to_have_value(prompt, timeout=10000)

        page.get_by_test_id("scene-studio-send").click()
        expect(page).to_have_url(f"{scene_server_url}/cockpit/#/generate", timeout=10000)
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_H3, timeout=20000)
        expect(page.get_by_test_id("generate-prompt")).to_have_value(prompt, timeout=15000)
        expect(page.get_by_test_id("prompt-open-scene-studio")).to_be_visible()
        assert not page_errors
    finally:
        context.close()


def test_scene_studio_pose_map_handoff(scene_server_url, scene_browser):
    import json

    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.add_init_script("localStorage.clear()")
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        page.get_by_test_id("scene-studio-action-go").click()
        expect(page.get_by_test_id("scene-studio-prompt")).not_to_have_value("Hit New scene.", timeout=15000)

        pose_open = page.get_by_test_id("scene-studio-pose-open")
        expect(pose_open).to_be_enabled(timeout=15000)
        pose_open.click()
        modal = page.get_by_test_id("pose-modal")
        expect(modal).to_be_visible(timeout=20000)
        expect(page.locator('[data-testid="pose-viewport"] canvas')).to_have_count(1)
        page.locator('[data-map-kind="pose"]').click()
        page.locator('[data-pose-preset="raised-arm"]').click()
        page.get_by_test_id("pose-preset-name").fill("E2E custom pose")
        page.get_by_test_id("pose-preset-save").click()
        expect(page.locator("[data-pose-user-preset]")).to_have_count(1, timeout=5000)
        expect(page.locator("[data-pose-user-preset]")).to_contain_text("E2E custom pose")
        page.get_by_test_id("pose-apply").click()
        expect(modal).to_be_hidden(timeout=30000)

        item = page.get_by_test_id("scene-studio-pose-item")
        expect(item).to_be_visible(timeout=10000)
        expect(item).to_contain_text("pose")
        expect(item).to_contain_text("image_refs")
        subject_select = item.get_by_test_id("scene-studio-pose-subject")
        expect(subject_select).to_be_visible()
        expect(subject_select.locator("option")).to_have_count(3)
        subject_select.select_option("<Subject 1>")
        expect(subject_select).to_have_value("<Subject 1>")

        # Add a second pose map and verify both survive a reload.
        page.get_by_test_id("scene-studio-pose-add").click()
        expect(modal).to_be_visible(timeout=20000)
        expect(page.locator('[data-testid="pose-viewport"] canvas')).to_have_count(1)
        page.locator('[data-map-kind="pose"]').click()
        page.locator('[data-pose-preset="kneel"]').click()
        page.get_by_test_id("pose-apply").click()
        expect(modal).to_be_hidden(timeout=30000)
        expect(page.get_by_test_id("scene-studio-pose-extra-item")).to_have_count(1, timeout=10000)
        extra_subject = page.get_by_test_id("scene-studio-pose-extra-subject-0")
        expect(extra_subject).to_be_visible()
        extra_subject.select_option("<Subject 2>")
        expect(extra_subject).to_have_value("<Subject 2>")

        page.reload()
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-pose-item")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-pose-extra-item")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-pose-subject")).to_have_value("<Subject 1>")
        expect(page.get_by_test_id("scene-studio-pose-extra-subject-0")).to_have_value("<Subject 2>")

        # Prompt Enhancer receives the per-character pose bindings.
        page.get_by_test_id("scene-studio-enhance").click()
        prompt_box = page.get_by_test_id("scene-studio-prompt")
        expect(prompt_box).to_have_value(
            re.compile("Apply each bound control map to its named subject only"),
            timeout=15000,
        )
        expect(prompt_box).to_have_value(
            re.compile(r"<Subject 1> uses control map 1, <Subject 2> uses control map 2"),
        )
        variants = page.get_by_test_id("scene-studio-variants")
        expect(variants).to_be_visible()
        expect(page.get_by_test_id("scene-studio-variant-card")).to_have_count(1)
        expect(page.get_by_test_id("scene-studio-variant-card")).to_contain_text("ENHANCED STORYBOARD")
        page.get_by_test_id("scene-studio-variation").click()
        expect(page.get_by_test_id("scene-studio-variant-card")).to_have_count(2, timeout=15000)
        expect(page.get_by_test_id("scene-studio-variant-card").first).to_have_attribute("data-variant-mode", "variation")
        page.get_by_test_id("scene-studio-variant-use").last.click()
        expect(prompt_box).to_have_value(re.compile("^ENHANCED STORYBOARD: "), timeout=5000)
        page.get_by_test_id("scene-studio-enhance-undo").click()

        page.get_by_test_id("scene-studio-send").click()
        expect(page).to_have_url(f"{scene_server_url}/cockpit/#/generate", timeout=10000)
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_H3, timeout=20000)
        json_box = page.get_by_test_id("generate-settings-json")
        expect(json_box).to_be_visible(timeout=15000)
        settings = json.loads(json_box.input_value())
        pose_cam = settings.get("studio_pose_camera")
        assert isinstance(pose_cam, dict) and pose_cam["version"] == 1
        assert pose_cam["mapKind"] == "pose" and pose_cam["palette"] == "openpose-coco"
        assert pose_cam["joints"]["shoulderL"]["z"] != 0 or pose_cam["joints"]["elbowL"]["x"] != 0
        refs = settings.get("image_refs")
        assert isinstance(refs, list) and len(refs) >= 2
        assert refs[-1].endswith(".png") and refs[-2].endswith(".png")
        assert refs[-1] != refs[-2]
        assert Path(refs[-1]).exists() and Path(refs[-2]).exists()
        assert not page_errors
    finally:
        context.close()


def test_scene_studio_native_controls(scene_server_url, scene_browser):
    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        prompt_box = page.get_by_test_id("scene-studio-prompt")
        meta = page.get_by_test_id("scene-studio-meta")

        page.get_by_test_id("scene-studio-force-forceIntro").click()
        expect(meta).to_contain_text("forced Intro", timeout=15000)
        expect(prompt_box).not_to_have_value("Hit New scene.", timeout=10000)

        page.get_by_test_id("scene-studio-field-useInBypass").click()
        page.get_by_test_id("scene-studio-field-inBypassText").fill("BYPASS MARKER")
        expect(prompt_box).to_have_value(
            re.compile("BYPASS MARKER"), timeout=15000
        )

        page.get_by_test_id("scene-studio-field-useMeme").click()
        page.get_by_test_id("scene-studio-field-memeText0").fill("MEME UI MARKER")
        page.get_by_test_id("scene-studio-action-go").click()
        expect(prompt_box).to_have_value(
            re.compile("MEME UI MARKER"), timeout=15000
        )

        page.get_by_test_id("scene-studio-field-cast").select_option("custom")
        expect(page.get_by_test_id("scene-studio-field-lab0")).to_be_visible(timeout=10000)
        page.get_by_test_id("scene-studio-field-customN").select_option("3")
        expect(page.get_by_test_id("scene-studio-field-lab2")).to_be_visible(timeout=10000)

        page.locator(".jump a").first.click()
        expect(page).to_have_url(f"{scene_server_url}/cockpit/#/scene-studio")
        assert not page_errors
    finally:
        context.close()


def test_scene_studio_refs_localization_and_enhancer(scene_server_url, scene_browser, tmp_path):
    from PIL import Image

    ref_a = tmp_path / "refA.png"
    ref_b = tmp_path / "refB.png"
    ref_c = tmp_path / "refC.png"
    Image.new("RGB", (32, 32), (200, 40, 60)).save(ref_a)
    Image.new("RGB", (32, 32), (40, 80, 220)).save(ref_b)
    Image.new("RGB", (32, 32), (60, 200, 80)).save(ref_c)

    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.add_init_script("localStorage.clear()")
    try:
        cleared = context.request.delete(f"{scene_server_url}/cockpit/api/scene-studio/saves")
        assert cleared.ok
        uploaded = context.request.post(
            f"{scene_server_url}/cockpit/api/media/upload",
            multipart={"file": {"name": "refC.png", "mimeType": "image/png", "buffer": ref_c.read_bytes()}},
        )
        assert uploaded.ok
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)

        # Russian schema labels and selected option description.
        expect(page.get_by_test_id("scene-studio-section-secPeople")).to_contain_text("Люди", timeout=15000)
        expect(page.get_by_test_id("scene-studio-desc-cast")).to_be_visible(timeout=10000)
        desc_text = page.get_by_test_id("scene-studio-desc-cast").inner_text()
        assert re.search("[А-Яа-яЁё]", desc_text)

        # Upload ordered reference images and reorder them.
        page.get_by_test_id("scene-studio-ref-input").set_input_files([str(ref_a), str(ref_b)])
        expect(page.get_by_test_id("scene-studio-ref-item")).to_have_count(2, timeout=15000)
        expect(page.get_by_test_id("scene-studio-refs-count")).to_contain_text("2 / 9")
        first_item = page.get_by_test_id("scene-studio-ref-item").nth(0)
        expect(first_item).to_contain_text("Picture 1")
        expect(first_item).to_contain_text("refA.png")
        page.get_by_test_id("scene-studio-ref-up").nth(1).click()
        expect(page.get_by_test_id("scene-studio-ref-item").nth(0)).to_contain_text("refB.png", timeout=10000)

        # Add a reference from the Cockpit Media Library, then remove it.
        page.get_by_test_id("scene-studio-ref-pick").click()
        expect(page.get_by_test_id("media-picker-dialog")).to_be_visible(timeout=10000)
        picked_item = page.locator(".picker-item", has_text="refC.png").first
        expect(picked_item).to_be_visible(timeout=10000)
        picked_item.click()
        page.get_by_test_id("picker-confirm").click()
        expect(page.get_by_test_id("scene-studio-ref-item")).to_have_count(3, timeout=10000)
        expect(page.get_by_test_id("scene-studio-ref-item").nth(2)).to_contain_text("refC.png")
        expect(page.get_by_test_id("scene-studio-refs-count")).to_contain_text("3 / 9")
        page.get_by_test_id("scene-studio-ref-remove").nth(2).click()
        expect(page.get_by_test_id("scene-studio-ref-item")).to_have_count(2, timeout=10000)

        # Enhance prompt through the injected WanGP Prompt Enhancer, then undo.
        page.get_by_test_id("scene-studio-action-go").click()
        prompt_box = page.get_by_test_id("scene-studio-prompt")
        expect(prompt_box).not_to_have_value("Hit New scene.", timeout=15000)
        original_prompt = prompt_box.input_value()
        enhance_button = page.get_by_test_id("scene-studio-enhance")
        expect(enhance_button).to_be_enabled(timeout=15000)
        enhance_button.click()
        expect(prompt_box).to_have_value(
            re.compile("^ENHANCED STORYBOARD:"), timeout=15000
        )
        expect(page.get_by_test_id("scene-studio-enhance-undo")).to_be_visible()
        page.get_by_test_id("scene-studio-enhance-undo").click()
        expect(prompt_box).to_have_value(original_prompt, timeout=10000)

        # One-click variation reuses the enhancer with a variation instruction, then undo.
        variation_button = page.get_by_test_id("scene-studio-variation")
        expect(variation_button).to_be_enabled(timeout=15000)
        variation_button.click()
        expect(prompt_box).to_have_value(
            re.compile("Create a fresh variation of this scene"), timeout=15000
        )
        page.get_by_test_id("scene-studio-enhance-undo").click()
        expect(prompt_box).to_have_value(original_prompt, timeout=10000)

        # Save/load restores references together with the prompt.
        page.get_by_test_id("scene-studio-save-prompt").click()
        expect(page.get_by_test_id("scene-studio-save-row")).to_have_count(1, timeout=10000)
        page.get_by_test_id("scene-studio-ref-clear").click()
        expect(page.get_by_test_id("scene-studio-ref-item")).to_have_count(0, timeout=10000)
        page.get_by_test_id("scene-studio-save-load").first.click()
        expect(page.get_by_test_id("scene-studio-ref-item")).to_have_count(2, timeout=10000)
        expect(page.get_by_test_id("scene-studio-ref-item").nth(0)).to_contain_text("refB.png")

        # Clearing saved prompts uses the Cockpit confirmation dialog.
        page.get_by_test_id("scene-studio-clear-saves").click()
        expect(page.locator(".confirm-dialog")).to_be_visible(timeout=10000)
        page.get_by_role("button", name="Отмена", exact=True).click()
        expect(page.get_by_test_id("scene-studio-save-row")).to_have_count(1, timeout=10000)
        page.get_by_test_id("scene-studio-clear-saves").click()
        page.get_by_role("button", name="Очистить", exact=True).click()
        expect(page.get_by_test_id("scene-studio-save-row")).to_have_count(0, timeout=10000)

        # Handoff sends prompt and ordered image_refs to Generate.
        sent_prompt = prompt_box.input_value()
        page.get_by_test_id("scene-studio-send").click()
        expect(page).to_have_url(f"{scene_server_url}/cockpit/#/generate", timeout=10000)
        expect(page.get_by_test_id("generate-prompt")).to_have_value(sent_prompt, timeout=15000)
        slot = page.get_by_test_id("media-slot-image_refs")
        expect(slot).to_be_visible(timeout=15000)
        expect(slot).to_contain_text("2 files", timeout=15000)
        title = slot.locator(".media-slot-value").get_attribute("title") or ""
        assert "refB.png" in title and "refA.png" in title
        assert title.index("refB.png") < title.index("refA.png")
        assert not page_errors
    finally:
        context.close()


def test_scene_studio_enhancer_disabled_state(scene_server_url, scene_browser):
    import json

    reason = "Prompt Enhancer выключен в настройках WanGP. Включите его в Configuration и повторите."
    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.route(
        "**/api/scene-studio/enhance/status",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"enabled": False, "reason": reason}),
        ),
    )
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-enhance")).to_be_disabled(timeout=15000)
        expect(page.get_by_test_id("scene-studio-enhance-status")).to_contain_text("выключен", timeout=15000)
        expect(page.get_by_test_id("scene-studio-section-secPeople")).to_contain_text("Люди", timeout=15000)
        assert not page_errors
    finally:
        context.close()

def test_scene_studio_generate_now_panel(scene_server_url, scene_browser):
    import json

    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    submitted: list[dict] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_request(request):
        if request.method == "POST" and request.url.endswith("/api/jobs"):
            try:
                submitted.append(json.loads(request.post_data or "{}"))
            except ValueError:
                pass

    page.on("request", on_request)
    page.add_init_script("localStorage.clear()")
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        page.get_by_test_id("scene-studio-action-go").click()
        expect(page.get_by_test_id("scene-studio-prompt")).not_to_have_value("Hit New scene.", timeout=15000)

        panel = page.get_by_test_id("scene-studio-generate")
        expect(panel).to_be_visible(timeout=10000)
        model_select = page.get_by_test_id("scene-studio-gen-model")
        expect(model_select).to_have_value(MODEL_H3, timeout=15000)
        expect(page.get_by_test_id("scene-studio-gen-media")).to_have_attribute("href", "#/gallery")
        draft_toggle = page.get_by_test_id("scene-studio-gen-draft")
        expect(draft_toggle).not_to_be_checked()
        draft_toggle.check()
        expect(draft_toggle).to_be_checked()
        draft_toggle.uncheck()
        expect(draft_toggle).not_to_be_checked()

        page.get_by_test_id("scene-studio-gen-kind-image").click()
        expect(model_select).not_to_have_value(MODEL_H3, timeout=10000)
        expect(model_select.locator("option")).to_have_count(1)

        page.get_by_test_id("scene-studio-gen-kind-video").click()
        expect(model_select).to_have_value(MODEL_H3, timeout=10000)
        run_button = page.get_by_test_id("scene-studio-generate-run")
        expect(run_button).to_be_enabled(timeout=15000)
        run_button.click()
        status = page.get_by_test_id("scene-studio-gen-status")
        expect(status).to_be_visible(timeout=10000)
        expect(status).to_have_attribute("data-job-status", "completed", timeout=20000)

        result = page.get_by_test_id("scene-studio-gen-result")
        expect(result).to_be_visible(timeout=10000)
        result_path = result.get_attribute("data-result-path") or ""
        assert result_path.endswith(".png") and Path(result_path).exists()

        expect(page.get_by_test_id("scene-studio-result-versions")).to_be_visible(timeout=10000)
        expect(page.get_by_test_id("scene-studio-result-version")).to_have_count(1, timeout=10000)
        expect(page.get_by_test_id("scene-studio-result-version").first).to_have_attribute(
            "data-result-path", result_path
        )
        expect(page.get_by_test_id("scene-studio-result-version-current")).to_be_visible()

        page.get_by_test_id("scene-studio-gen-use-result").click()
        expect(page.get_by_test_id("scene-studio-ref-item")).to_have_count(1, timeout=10000)
        expect(page.get_by_test_id("scene-studio-ref-item").first).to_contain_text(Path(result_path).name)

        # The result-to-scene binding survives a reload through the scene draft.
        page.reload()
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-gen-result")).to_have_attribute(
            "data-result-path", result_path, timeout=15000
        )

        assert submitted
        payload = submitted[-1].get("settings", {})
        assert payload["model_type"] == MODEL_H3
        assert "subject_definitions:" in payload["prompt"]
        assert not page_errors
    finally:
        context.close()

def _wait_backend_history(url: str, context, expected_count: int) -> list[dict]:
    deadline = time.time() + 10
    last: list[dict] = []
    while time.time() < deadline:
        response = context.request.get(f"{url}/cockpit/api/scene-studio/history")
        if response.ok:
            last = response.json().get("history", [])
            if len(last) == expected_count:
                return last
        time.sleep(0.1)
    raise AssertionError(f"Expected {expected_count} persisted history entries, got {len(last)}")


def test_scene_studio_image_result_as_video_start_frame(scene_server_url, scene_browser):
    import json

    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    submitted: list[dict] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_request(request):
        if request.method == "POST" and request.url.endswith("/api/jobs"):
            try:
                submitted.append(json.loads(request.post_data or "{}"))
            except ValueError:
                pass

    page.on("request", on_request)
    page.add_init_script("localStorage.clear()")
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        page.get_by_test_id("scene-studio-action-go").click()
        expect(page.get_by_test_id("scene-studio-prompt")).not_to_have_value("Hit New scene.", timeout=15000)

        panel = page.get_by_test_id("scene-studio-generate")
        expect(panel).to_be_visible(timeout=10000)
        model_select = page.get_by_test_id("scene-studio-gen-model")
        page.get_by_test_id("scene-studio-gen-kind-image").click()
        expect(model_select).to_have_value(MODEL_QWEN, timeout=15000)

        run_button = page.get_by_test_id("scene-studio-generate-run")
        expect(run_button).to_be_enabled(timeout=15000)
        run_button.click()
        status = page.get_by_test_id("scene-studio-gen-status")
        expect(status).to_have_attribute("data-job-status", "completed", timeout=20000)
        result = page.get_by_test_id("scene-studio-gen-result")
        expect(result).to_be_visible(timeout=10000)
        result_path = result.get_attribute("data-result-path") or ""
        assert result_path.endswith(".png") and Path(result_path).exists()

        page.get_by_test_id("scene-studio-gen-use-start").click()
        start_frame = page.get_by_test_id("scene-studio-gen-start-frame")
        expect(start_frame).to_be_visible(timeout=10000)
        expect(start_frame).to_have_attribute("data-start-path", result_path)
        expect(page.get_by_test_id("scene-studio-ref-item")).to_have_count(0)

        # The start frame stays in the scene draft across a reload.
        page.reload()
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-gen-start-frame")).to_have_attribute(
            "data-start-path", result_path, timeout=15000
        )

        page.get_by_test_id("scene-studio-gen-kind-video").click()
        model_select.select_option(MODEL_VIDEO)
        expect(model_select).to_have_value(MODEL_VIDEO, timeout=15000)
        expect(run_button).to_be_enabled(timeout=15000)
        run_button.click()
        deadline = time.time() + 15
        while len(submitted) < 2 and time.time() < deadline:
            page.wait_for_timeout(100)
        assert len(submitted) >= 2
        payload = submitted[-1].get("settings", {})
        assert payload["model_type"] == MODEL_VIDEO
        assert payload["image_start"] == result_path
        assert "image_refs" not in payload

        page.get_by_test_id("scene-studio-gen-start-clear").click()
        expect(page.get_by_test_id("scene-studio-gen-start-frame")).to_have_count(0, timeout=10000)
        assert not page_errors
    finally:
        context.close()


def test_scene_studio_templates(scene_server_url, scene_browser):
    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.add_init_script("localStorage.clear()")
    try:
        cleared_history = context.request.delete(f"{scene_server_url}/cockpit/api/scene-studio/history")
        assert cleared_history.ok
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("scene-studio-templates")).to_be_visible(timeout=15000)

        page.get_by_test_id("scene-studio-template-quick").click()
        expect(page.get_by_test_id("scene-studio-field-useBj")).to_be_checked(timeout=15000)
        expect(page.get_by_test_id("scene-studio-field-useSex")).not_to_be_checked()
        prompt_box = page.get_by_test_id("scene-studio-prompt")
        expect(prompt_box).not_to_have_value("Hit New scene.", timeout=15000)
        quick_prompt = prompt_box.input_value()
        expect(page.get_by_test_id("scene-studio-history-row")).to_have_count(1, timeout=10000)
        expect(page.get_by_test_id("scene-studio-history-row").first).to_contain_text("Быстрая сцена")
        persisted = _wait_backend_history(scene_server_url, context, 1)
        assert "Быстрая сцена" in persisted[0]["label"]
        assert persisted[0]["text"] == quick_prompt

        page.get_by_test_id("scene-studio-template-date").click()
        expect(page.get_by_test_id("scene-studio-field-useIntro")).to_be_checked(timeout=15000)
        expect(page.get_by_test_id("scene-studio-field-useSex")).to_be_checked()
        expect(page.get_by_test_id("scene-studio-field-useBj")).not_to_be_checked()
        expect(page.get_by_test_id("scene-studio-history-row")).to_have_count(2, timeout=10000)
        _wait_backend_history(scene_server_url, context, 2)

        # Restore the older template snapshot, then delete and clear history.
        page.get_by_test_id("scene-studio-history-row").nth(1).get_by_test_id("scene-studio-history-restore").click()
        expect(prompt_box).to_have_value(quick_prompt, timeout=10000)
        expect(page.get_by_test_id("scene-studio-field-useBj")).to_be_checked(timeout=10000)
        page.get_by_test_id("scene-studio-history-row").first.get_by_test_id("scene-studio-history-delete").click()
        expect(page.get_by_test_id("scene-studio-history-row")).to_have_count(1, timeout=10000)
        _wait_backend_history(scene_server_url, context, 1)
        page.get_by_test_id("scene-studio-history-clear").click()
        expect(page.get_by_test_id("scene-studio-history-row")).to_have_count(0, timeout=10000)
        _wait_backend_history(scene_server_url, context, 0)
        expect(page.get_by_test_id("scene-studio-history-clear")).to_be_disabled()
        assert not page_errors
    finally:
        context.close()


def test_scene_library_timeline(scene_server_url, scene_browser):
    import json
    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        page.locator("summary").filter(has_text="Pose Library").click()
        gallery = page.locator(".scene-gallery")
        expect(gallery.locator("svg").first).to_be_visible()
        assert gallery.locator("canvas").count() == 0
        record = {"version": 1, "joints": {"shoulderL": {"x": 0, "y": 0, "z": 80}}}
        page.locator('.scene-library-tools input[type=file]').set_input_files({
            "name": "E2E-Rig.json", "mimeType": "application/json", "buffer": json.dumps(record).encode()
        })
        page.get_by_role("button", name="Import (1)").click(timeout=10000)
        page.get_by_placeholder("Search poses").fill("E2E-Rig")
        gallery.get_by_role("button", name="E2E-Rig", exact=True).click(timeout=10000)
        expect(page.get_by_test_id("pose-modal")).to_be_visible(timeout=20000)
        expect(page.locator('[data-testid="pose-viewport"] canvas')).to_have_count(1)
        page.keyboard.press("Escape")
        expect(page.get_by_test_id("pose-modal")).not_to_be_visible()
        page.locator("summary").filter(has_text="Timeline").click()
        expect(page.get_by_label("Stage secIntro", exact=True)).to_be_visible()
        assert not errors
    finally:
        context.close()


def test_scene_library_windowing(scene_server_url, scene_browser):
    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    poses = [{"id": f"{i:064x}", "name": f"Rig {i}", "joints": {"neck": {"x": 1, "y": 2, "z": 3}}}
             for i in range(4096)]
    page.route("**/api/scene-studio/pose-libs", lambda route: route.fulfill(json={"revision": 1, "poses": poses}))
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        page.locator("summary").filter(has_text="Pose Library").click()
        gallery = page.locator(".scene-gallery")
        expect(gallery.locator("svg")).to_have_count(12)
        gallery.evaluate("element => element.scrollTop = element.scrollHeight")
        expect(gallery.get_by_role("button", name="Rig 4095", exact=True)).to_be_visible()
        assert gallery.locator("svg").count() <= 12
        assert gallery.locator("canvas").count() == 0
        page.get_by_placeholder("Search poses").fill("Rig 3123")
        expect(gallery.locator("svg")).to_have_count(1)
        expect(gallery.get_by_role("button", name="Rig 3123", exact=True)).to_be_visible()
    finally:
        context.close()



def test_scene_library_pack_metadata_filters_and_detail(scene_server_url, scene_browser):
    import io
    import json
    import zipfile
    from PIL import Image

    stream = io.BytesIO()
    Image.new("RGB", (32, 32), (230, 190, 40)).save(stream, "PNG")
    marker = {
        "version": 1,
        "poses": [{
            "id": "kneel",
            "name": "PD-E2E Kneel",
            "control": {"pose": "control/kneel-pose.png"},
            "category": "floor",
            "people": ["female"],
            "acts": ["oral", "pose"],
            "stages": ["tease", "bj"],
            "aliases": ["on knees"],
            "camera_en": "low angle",
            "orientation": "front",
            "geometry_en": "Both knees on the floor",
            "brief_en": "Hands on thighs",
        }],
    }
    pack = io.BytesIO()
    with zipfile.ZipFile(pack, "w") as archive:
        archive.writestr("resources/poses/poses.json", json.dumps(marker))
        archive.writestr("resources/poses/control/kneel-pose.png", stream.getvalue())

    context = scene_browser.new_context(viewport={"width": 1500, "height": 950})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    try:
        page.goto(f"{scene_server_url}/cockpit/#/scene-studio")
        expect(page.get_by_test_id("scene-studio-shell")).to_be_visible(timeout=15000)
        page.locator("summary").filter(has_text="Pose Library").click()
        page.locator(".scene-library-tools input[type=file]").first.set_input_files({
            "name": "paintdeck-pack.zip",
            "mimeType": "application/zip",
            "buffer": pack.getvalue(),
        })
        page.get_by_role("button", name="Import (1)").click(timeout=10000)
        page.get_by_placeholder("Search poses").fill("PD-E2E")
        gallery = page.locator(".scene-gallery")
        card = gallery.get_by_role("button", name="PD-E2E Kneel", exact=True)
        expect(card).to_be_visible(timeout=10000)
        expect(card.locator("img")).to_be_visible()

        page.get_by_label("Details PD-E2E Kneel").click()
        detail = page.get_by_test_id("scene-pose-detail")
        expect(detail).to_be_visible()
        expect(detail).to_contain_text("GPL-3.0")
        expect(detail).to_contain_text("paintdeck-pack")
        expect(detail).to_contain_text("pose")

        page.get_by_label("Pose category").select_option("floor")
        expect(card).to_be_visible()
        page.get_by_label("Pose person").select_option("female")
        page.get_by_label("Pose act").select_option("oral")
        page.get_by_label("Pose stage").select_option("tease")
        page.get_by_label("Pose map type").select_option("pose")
        expect(card).to_be_visible()
        page.get_by_label("Pose map type").select_option("reference")
        expect(card).to_have_count(0, timeout=5000)
        expect(page.locator("summary").filter(has_text="Pose Library")).to_contain_text("Pose Library · 0")
        assert not errors
    finally:
        context.close()
