"""Browser E2E for Stage 6 system views (Models, Dashboard, Resources, Plugins, Settings)."""
import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pytest
from fastapi import FastAPI
from playwright.sync_api import expect, sync_playwright
import uvicorn

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_generate import _GenSession, _free_port, MODEL_QWEN, MODEL_VIDEO  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402


@pytest.fixture(scope="module")
def sys_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-stage6-system")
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
        [("1024x1024", "1024x1024")],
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
    yield f"http://127.0.0.1:{port}", root, session
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def sys_browser():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def test_stage6_system_views_end_to_end(sys_server_url, sys_browser):
    base_url, _root, _session = sys_server_url
    context = sys_browser.new_context(viewport={"width": 1600, "height": 1000})
    page = context.new_page()
    page_errors: list[str] = []
    root_api_calls: list[str] = []
    telemetry_calls: list[float] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_request(req):
        parsed = urlparse(req.url)
        if parsed.path.startswith("/api/"):
            root_api_calls.append(req.url)
        if parsed.path.endswith("/cockpit/api/telemetry"):
            telemetry_calls.append(time.monotonic())

    page.on("request", on_request)

    try:
        # --- Settings + /api/licenses endpoint ---
        page.goto(f"{base_url}/cockpit/#/settings")
        expect(page.get_by_test_id("settings-view")).to_be_visible(timeout=20000)
        expect(page.get_by_test_id("settings-core-version")).not_to_be_empty()
        expect(page.get_by_test_id("settings-plugin-version")).not_to_be_empty()
        expect(page.get_by_test_id("settings-api-url")).to_contain_text("/cockpit/api/")
        original_size = page.viewport_size
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_function("""() => {
            const nav = document.querySelector('.nav-strip').getBoundingClientRect();
            const active = document.querySelector('.nav-link.active').getBoundingClientRect();
            return active.left >= nav.left - 1 && active.right <= nav.right + 1;
        }""")
        page.set_viewport_size(original_size)
        expect(page.get_by_test_id("settings-open-wangp")).to_have_attribute("href", "/")
        assert page.get_by_test_id("settings-open-classic-studio").count() == 0
        expect(page.get_by_test_id("topbar-plugin-version")).to_contain_text("2.2.0-rc.1")
        expect(page.locator("#settings-registry-table, [data-testid='settings-registry-table'] tbody tr").first).to_be_visible()
        page.get_by_test_id("settings-licenses-toggle").click()
        expect(page.get_by_test_id("license-text")).to_contain_text("Apache", timeout=10000)
        lic_resp = httpx.get(f"{base_url}/cockpit/api/licenses", timeout=10)
        assert lic_resp.status_code == 200 and len(lic_resp.json()["licenses"]) == 2

        # --- Models -> Workflow handoff and Generate handoff ---
        page.goto(f"{base_url}/cockpit/#/models")
        expect(page.get_by_test_id("models-view")).to_be_visible(timeout=15000)
        expect(page.locator("[data-testid='models-list'] .vw-list-item")).to_have_count(2, timeout=15000)
        page.locator(f'[data-model-type="{MODEL_QWEN}"]').click()
        expect(page.get_by_test_id("model-availability-badge")).to_contain_text("Files ready")
        expect(page.get_by_test_id("model-presets")).to_be_visible()

        page.get_by_test_id("model-use-workflow").click()
        expect(page).to_have_url(f"{base_url}/cockpit/#/workflow", timeout=10000)
        expect(page.locator('.wf-node[data-node-type="generate_image"]').first).to_be_visible(timeout=20000)
        expect(page.get_by_test_id("graph-inspector")).to_have_attribute("data-node-type", "generate_image")
        expect(page.get_by_test_id("inspector-model-select")).to_have_value(MODEL_QWEN)

        page.goto(f"{base_url}/cockpit/#/models")
        expect(page.get_by_test_id("models-list")).to_be_visible(timeout=15000)
        page.locator(f'[data-model-type="{MODEL_VIDEO}"]').click()
        page.get_by_test_id("model-open-generate").click()
        expect(page).to_have_url(f"{base_url}/cockpit/#/generate", timeout=10000)
        expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_VIDEO, timeout=20000)

        # --- Dashboard summary and cards ---
        page.goto(f"{base_url}/cockpit/#/dashboard")
        expect(page.get_by_test_id("dashboard-view")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("dash-models-card")).to_contain_text("models")
        expect(page.get_by_test_id("dash-plugins-card")).to_be_visible()

        # --- Resources polling ~2 s, stops on Models, visibility gating, popover ---
        telemetry_calls.clear()
        page.goto(f"{base_url}/cockpit/#/resources")
        expect(page.get_by_test_id("resources-view")).to_be_visible(timeout=15000)
        expect(page.locator(".vw-sparkline").first).to_be_visible()
        expect(page.get_by_test_id("resource-cpu-value")).to_be_visible()
        expect(page.get_by_test_id("resource-temp-value").or_(page.get_by_test_id("resource-temp-unavailable"))).to_be_visible()
        page.wait_for_timeout(4600)
        # Poller ticks every 2 s -> at least 3 requests over 4.6 s (or >=2 if first fetch slightly delayed).
        assert len(telemetry_calls) >= 3, f"Expected ~2 s telemetry polling on Resources, got {len(telemetry_calls)} calls"

        # Navigate away with popover closed: over a 4.4 s window an unstopped 2 s poller would produce >=2 calls,
        # whereas the 15 s GPU chip can produce at most 1.
        page.goto(f"{base_url}/cockpit/#/models")
        expect(page.get_by_test_id("models-view")).to_be_visible(timeout=15000)
        page.wait_for_timeout(700)
        mark = len(telemetry_calls)
        page.wait_for_timeout(4400)
        assert len(telemetry_calls) - mark <= 1, f"Telemetry kept polling off Resources: {len(telemetry_calls) - mark} calls"

        # Open GPU SystemPopover on Models -> resumes 2 s polling; close -> stops.
        page.get_by_test_id("gpu-chip").click()
        expect(page.get_by_test_id("system-popover")).to_be_visible()
        mark = len(telemetry_calls)
        page.wait_for_timeout(4500)
        assert len(telemetry_calls) - mark >= 2, "SystemPopover did not drive 2 s polling"
        page.get_by_test_id("system-popover-close").click()
        expect(page.get_by_test_id("system-popover")).to_be_hidden()
        page.wait_for_timeout(700)
        mark = len(telemetry_calls)
        page.wait_for_timeout(4400)
        assert len(telemetry_calls) - mark <= 1

        # Tab hidden -> live polling suppressed; restored to visible -> resumes.
        page.goto(f"{base_url}/cockpit/#/resources")
        expect(page.get_by_test_id("resources-view")).to_be_visible(timeout=15000)
        page.wait_for_timeout(600)
        page.evaluate(
            "Object.defineProperty(document, 'visibilityState', { get: () => 'hidden', configurable: true });"
            " document.dispatchEvent(new Event('visibilitychange'));"
        )
        page.wait_for_timeout(700)
        mark = len(telemetry_calls)
        page.wait_for_timeout(4300)
        assert len(telemetry_calls) - mark == 0, "Telemetry polled while visibilityState was hidden"
        page.evaluate(
            "Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });"
            " document.dispatchEvent(new Event('visibilitychange'));"
        )
        page.wait_for_timeout(2600)
        assert len(telemetry_calls) - mark >= 1, "Telemetry did not resume after becoming visible"

        # --- Plugin Health table, state legend, refresh POST ---
        page.goto(f"{base_url}/cockpit/#/plugins")
        expect(page.get_by_test_id("plugins-view")).to_be_visible(timeout=15000)
        expect(page.get_by_test_id("plugins-table")).to_be_visible(timeout=15000)
        page.get_by_text("All statuses", exact=True).click()
        for state in ("current", "behind", "fork", "fork-diverged", "stale-refs", "upstream-gone", "fork-detached"):
            expect(page.locator(".pill-list .vw-badge", has_text=state).first).to_be_visible()
        expect(page.locator('[data-testid="plugin-state-badge"]').first).to_be_visible(timeout=20000)
        expect(page.locator('[data-testid="plugin-compat-cell"] [data-compatible]').first).to_be_visible(timeout=15000)
        with page.expect_response(lambda r: r.url.endswith("/cockpit/api/plugins/health/refresh") and r.request.method == "POST", timeout=20000) as resp_info:
            page.get_by_test_id("plugins-refresh").click()
        assert resp_info.value.ok
        expect(page.get_by_test_id("plugin-scan-status")).to_be_visible()

        assert page_errors == [], f"Page errors: {page_errors}"
        assert root_api_calls == [], f"Requests leaked to root /api/: {root_api_calls[:5]}"
    finally:
        context.close()
