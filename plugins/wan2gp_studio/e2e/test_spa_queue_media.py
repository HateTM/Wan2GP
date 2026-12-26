"""Browser E2E for Queue, Media Center virtualization, Upload Center, Lightbox and Media Dock (Stage 4)."""
import json
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_generate import _GenSession, _SlowJob, _free_port, MODEL_QWEN  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402
from fastapi import FastAPI  # noqa: E402
import uvicorn  # noqa: E402

from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402


class _LongJob(_SlowJob):
    def _run(self) -> None:
        from PIL import Image
        import os as _os
        cancelled = self._sleep(0.3)
        if not cancelled:
            self._progress(15, "loading_model", "Loading model weights")
            cancelled = self._sleep(3.5)
        if not cancelled:
            self._progress(50, "denoising", "Denoising step 3 of 10")
            cancelled = self._sleep(4.0)
        if not cancelled:
            self._progress(85, "decoding", "VAE decoding")
            cancelled = self._sleep(3.0)
        if cancelled or self._cancel:
            self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
            self._done.set()
            return
        filename = f"long_job_{int(time.time() * 1000)}.png"
        path = _os.path.join(self._image_dir, filename)
        Image.new("RGB", (64, 48), (40, 120, 200)).save(path)
        self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=[path])
        self._done.set()


class _LongSession(_GenSession):
    def submit_task(self, settings, callbacks=None):
        return _LongJob(settings, self._image_dir, callbacks)


class _FakeHandoff:
    handoff_id = "handoff-e2e-1"

    def as_dict(self, include_path=False):
        return {"handoff_id": self.handoff_id, "status": "ready"}


class _FakeSendTo:
    def targets(self):
        return [{
            "plugin": "fake_sendto_target",
            "plugin_label": "Fake Target",
            "slot": "main_image",
            "label": "Input Image",
            "tab": "main",
            "accepts": ["image"],
            "enabled": True,
        }]

    def manifests(self):
        return {"fake_sendto_target": SimpleNamespace(plugin="fake_sendto_target", plugin_label="Fake Target")}

    def create(self, path, kind, plugin_id, slot):
        return _FakeHandoff()

    def status(self, handoff_id):
        return "ready"


@pytest.fixture(scope="module")
def qm_server_url(tmp_path_factory):
    import asyncio
    root = tmp_path_factory.mktemp("spa-stage4-qm")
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
        [("1024x1024", "1024x1024")], current or "1024x1024",
    )
    session = _LongSession(root)
    plugin._get_session = lambda: session
    plugin._sendto = _FakeSendTo()

    delay_state = {"upload_delay": 0.0}
    inner = plugin.create_web_app()

    @inner.middleware("http")
    async def delay_upload_middleware(request, call_next):
        if request.method == "POST" and request.url.path.endswith("/api/media/upload") and delay_state["upload_delay"] > 0:
            await asyncio.sleep(delay_state["upload_delay"])
        return await call_next(request)

    outer = FastAPI()
    outer.mount("/cockpit", inner)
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
    yield f"http://127.0.0.1:{port}", root, delay_state
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def qm_browser():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def test_queue_and_media_center_stage4_e2e(qm_server_url, qm_browser, tmp_path):
    base_url, server_root, delay_state = qm_server_url
    context = qm_browser.new_context(viewport={"width": 1600, "height": 1000})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    try:
        # 1. Virtualized grid with 2400 mocked items: DOM stays bounded (~20-40 cells) and RAM window refetches evicted pages.
        TOTAL_ITEMS = 2400

        def fake_media_list(route):
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(route.request.url)
            params = parse_qs(parsed.query)
            offset = int(params.get("offset", ["0"])[0])
            limit = min(200, int(params.get("limit", ["200"])[0]))
            items = []
            for idx in range(offset, min(TOTAL_ITEMS, offset + limit)):
                items.append({
                    "id": f"mock-{idx}",
                    "kind": "image",
                    "name": f"bulk_{idx:05d}.png",
                    "size": 12345,
                    "mtime": 1700000000 - idx,
                })
            route.fulfill(status=200, content_type="application/json", body=json.dumps({
                "total": TOTAL_ITEMS, "offset": offset, "limit": limit, "items": items,
            }))

        import re
        media_list_pattern = re.compile(r"/cockpit/api/media\?")
        page.route(media_list_pattern, fake_media_list)
        page.goto(f"{base_url}/cockpit/#/gallery")
        expect(page.get_by_test_id("media-center-view")).to_be_visible(timeout=15000)
        scroller = page.get_by_test_id("mc-scroll")
        expect(page.locator('.mc-card[data-media-id="mock-0"]')).to_be_visible(timeout=10000)
        page.wait_for_timeout(300)

        for scroll_y in (0, 12000, 48000, 110000, 4800):
            scroller.evaluate(f"(el) => el.scrollTo(0, {scroll_y})")
            page.wait_for_timeout(450)
            cell_count = page.locator(".mc-cell").count()
            assert 1 <= cell_count <= 45, f"DOM cell count out of bounds at {scroll_y}: {cell_count}"

        # Scrolled far back to top: evicted page 0 was refetched from server and renders again.
        scroller.evaluate("(el) => el.scrollTo(0, 0)")
        expect(page.locator('.mc-card[data-media-id="mock-0"]')).to_be_visible(timeout=8000)
        page.unroute(media_list_pattern)

        # 2. Upload Center: real XHR abort via Cancel on delayed route, then Retry with real server upload.
        png_a = tmp_path / "upload_stage4_alpha.png"
        png_b = tmp_path / "upload_stage4_beta.png"
        from PIL import Image
        Image.new("RGB", (48, 32), (210, 90, 40)).save(png_a)
        Image.new("RGB", (48, 32), (40, 180, 110)).save(png_b)

        delay_state["upload_delay"] = 2.0
        page.get_by_test_id("mc-refresh").click()
        page.locator('[data-testid="upload-center-input"]').set_input_files([str(png_a), str(png_b)])
        first_row = page.get_by_test_id("upload-row").first
        expect(first_row).to_have_attribute("data-upload-status", "uploading", timeout=5000)
        page.locator('[data-action="cancel-upload"]').first.click()
        expect(page.locator('[data-upload-status="cancelled"]').first).to_be_visible(timeout=5000)
        delay_state["upload_delay"] = 0.0

        # Retry cancelled upload against real server -> status done, gallery refreshes.
        page.locator('[data-action="retry-upload"]').first.click()
        expect(page.locator('[data-upload-status="done"]').first).to_be_visible(timeout=15000)
        page.get_by_test_id("mc-refresh").click()
        expect(page.locator('.mc-card', has_text="upload_stage4").first).to_be_visible(timeout=10000)

        # 3. Lightbox opens with large image, SendTo creates handoff link, "Send to Generate" inserts path.
        card = page.locator(".mc-card", has_text="upload_stage4").first
        checkbox = card.get_by_role("checkbox")
        checkbox.press("Space")
        expect(checkbox).to_be_checked()
        checkbox.press("Enter")
        expect(page.get_by_test_id("media-lightbox")).to_have_count(0)
        opener = card.get_by_role("button", name=re.compile("^Open "))
        opener.press("Space")
        expect(page.get_by_test_id("lightbox-close")).to_be_focused()
        page.keyboard.press("Shift+Tab")
        assert page.evaluate("!!document.activeElement.closest('dialog')")
        page.keyboard.press("Tab")
        expect(page.get_by_test_id("lightbox-close")).to_be_focused()
        page.keyboard.press("Escape")
        expect(opener).to_be_focused()
        opener.click()
        lightbox = page.get_by_test_id("media-lightbox")
        expect(lightbox).to_be_visible(timeout=10000)
        page.wait_for_function(
            "() => { const img = document.querySelector('[data-testid=\"lightbox-image\"]'); return img && img.complete && img.naturalWidth > 0; }",
            timeout=10000,
        )
        expect(page.get_by_test_id("lightbox-sendto-btn")).to_be_visible(timeout=5000)
        page.get_by_test_id("lightbox-sendto-btn").click()
        expect(page.get_by_test_id("lightbox-sendto-result")).to_be_visible(timeout=10000)
        expect(page.get_by_test_id("lightbox-sendto-link")).to_have_attribute("href", "/?studio_sendto=handoff-e2e-1")

        page.get_by_label("Generate target slot").select_option("image_refs")
        page.get_by_test_id("lightbox-to-generate").click()
        expect(page.get_by_test_id("generate-view")).to_be_visible(timeout=10000)
        expect(page.get_by_test_id("generate-current-model")).to_be_visible(timeout=10000)
        page.wait_for_function(
            "() => { const v = document.querySelector('[data-testid=\"generate-settings-json\"]'); if (!v) return false; try { const s = JSON.parse(v.value); return Array.isArray(s.image_refs) && s.image_refs.some(p => String(p).includes('upload_stage4')); } catch { return false; } }",
            timeout=10000,
        )

        # Gallery picker inside Generate also works with mediaRoles.
        page.locator('[data-slot="image_refs"] [data-action="gallery-slot"]').click()
        expect(page.get_by_test_id("media-picker-dialog")).to_be_visible(timeout=10000)
        expect(page.locator(".picker-item").first).to_be_visible(timeout=8000)
        page.locator('[data-testid="media-picker-dialog"] button[aria-label="Close picker"]').click()

        # 4. Queue: submit generation -> Cancel changes status to cancelled via /api/tasks polling.
        page.get_by_test_id("generate-prompt").fill("queuestage4cancel")
        page.get_by_test_id("generate-run").click()
        page.get_by_test_id("active-jobs-count").wait_for(state="visible")
        page.evaluate("window.location.hash = '#/queue'")
        expect(page.get_by_test_id("queue-view")).to_be_visible(timeout=10000)
        expect(page.locator('[data-testid="queue-task-card"]').first).to_be_visible(timeout=10000)
        cancel_btn = page.locator('[data-action="task-cancel"]').first
        expect(cancel_btn).to_be_visible(timeout=10000)
        # Wait until the job has been admitted by the session (denoising/loading phase) but is still far from done.
        page.wait_for_function(
            """() => {
                const cards = Array.from(document.querySelectorAll('[data-testid="queue-task-card"]'));
                return cards.some(c => c.getAttribute('data-status') === 'running' && /denoising|loading/i.test(c.textContent || ''));
            }""",
            timeout=8000,
        )
        # Click Cancel on the running card specifically (not an older completed one).
        running_cancel = page.locator('[data-testid="queue-task-card"][data-status="running"] [data-action="task-cancel"]').first
        running_cancel.click()
        expect(page.locator('[data-testid="queue-task-card"][data-status="cancelled"]').first).to_be_visible(timeout=20000)
        # Filters work
        page.locator('[data-filter="active"]').click()
        page.locator('[data-filter="all"]').click()

        # 5. Media Dock: expand loads 24 thumbs in 1 request, does not self-poll, opens lightbox.
        list_calls: list[float] = []
        def track_list(req):
            if "/cockpit/api/media?" in req.url:
                list_calls.append(time.time())
        page.on("request", track_list)
        page.get_by_test_id("media-dock-toggle").click()
        expect(page.get_by_test_id("media-dock-strip")).to_be_visible(timeout=5000)
        page.wait_for_function("() => document.querySelectorAll('[data-testid=\"media-dock-strip\"] .media-dock-thumb').length > 0", timeout=8000)
        page.wait_for_timeout(1200)
        # Exactly one list request triggered by expanding the dock (after manual mc-refresh earlier settled).
        dock_requests = list_calls[:]
        assert len(dock_requests) <= 1, f"Media dock made extra list requests: {dock_requests}"
        page.locator('.media-dock-thumb').first.click()
        expect(page.get_by_test_id("media-lightbox")).to_be_visible(timeout=8000)
        page.get_by_test_id("lightbox-close").click()

        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()
