"""Browser E2E for Cockpit as a WanGP app: the SPA is a same-origin iframe of the WanGP page and hears when its tab is hidden.

The WanGP page served at "/" embeds the real markup of the plugin tab (_build_app_tab) and keeps the lines of
syncWebViews (shared/gradio/app_navigation.js) that matter for an embedded app: the frame is loaded when its tab is
first shown and is then told "shown" or "hidden". The Gradio tab itself, its toolbar and the launch page behind
/cockpit/ need the live WanGP host: those belong to the manual acceptance pass.
"""
import os
import sys
import threading
import time
from urllib.parse import urlparse

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from playwright.sync_api import expect, sync_playwright
import uvicorn

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _path in (TESTS_DIR,):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from test_spa_generate import _GenSession, _free_port  # noqa: E402
from wan2gp_studio.plugin import WEB_PATH, WanGPStudioPlugin  # noqa: E402

WANGP_PAGE = """<!doctype html>
<html>
<head><meta charset="utf-8"><title>WanGP</title><style>body{margin:0;background:#0b0d12}</style></head>
<body>
__APP_TAB__
<script>
  // syncWebViews of shared/gradio/app_navigation.js, reduced to a single tab.
  const frame = document.querySelector('.wangp-addon-web-view iframe[data-src]');
  window.syncWebViews = shown => {
    if (frame.getAttribute('src')) frame.contentWindow.postMessage({wangpWebView: shown ? 'shown' : 'hidden'}, location.origin);
    else if (shown) frame.src = frame.dataset.src;
  };
  syncWebViews(true);
</script>
</body>
</html>"""


def _app_tab_html(plugin: WanGPStudioPlugin) -> str:
    """The markup WanGP renders in the plugin's tab."""
    import gradio as gr

    with gr.Blocks() as demo:
        plugin._build_app_tab()
    return next(str(block.value) for block in demo.blocks.values() if isinstance(block, gr.HTML))


@pytest.fixture(scope="module")
def tab_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-embedded-tab")
    for sub in ("images", "videos", "audio"):
        (root / sub).mkdir()
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(root / "images"),
        "save_path": str(root / "videos"),
        "audio_save_path": str(root / "audio"),
        "workspaces_dir": str(root / "workspaces"),
    }
    plugin._get_session = lambda: _GenSession(root)

    outer = FastAPI()

    @outer.get("/", include_in_schema=False)
    def wangp_page():
        return HTMLResponse(WANGP_PAGE.replace("__APP_TAB__", _app_tab_html(plugin)))

    outer.mount(WEB_PATH, plugin.create_web_app())
    config = uvicorn.Config(outer, host="127.0.0.1", port=_free_port(), log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    assert server.started
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def tab_browser():
    # Own browser for this module only: the session-wide fixture of conftest.py keeps its Playwright context open
    # across modules, and a second sync context in the same thread is refused ("Sync API inside an asyncio loop").
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def test_embedded_tab_pauses_polling_while_hidden(tab_server_url, tab_browser):
    context = tab_browser.new_context(viewport={"width": 1600, "height": 1000})
    page = context.new_page()
    api_calls: list[str] = []
    telemetry_calls: list[float] = []
    page_errors: list[str] = []

    def on_request(req):
        parsed = urlparse(req.url)
        if parsed.path.startswith(f"{WEB_PATH}/api/"):
            api_calls.append(req.url)
        if parsed.path == f"{WEB_PATH}/api/telemetry":
            telemetry_calls.append(time.monotonic())

    page.on("request", on_request)
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        page.goto(tab_server_url)
        # Chromium only builds the document of a same-origin frame: this is the real verdict on the framing headers.
        frame_element = page.locator(".wangp-addon-web-view iframe")
        expect(frame_element).to_have_attribute("src", f".{WEB_PATH}/?embedded=1")
        assert frame_element.evaluate("f => f.contentWindow !== window && f.contentDocument.querySelector('#root').childElementCount > 0"), (
            "The browser did not embed the Cockpit document"
        )
        frame_element.evaluate("f => { f.contentWindow.location.hash = '#/resources'; }")
        frame = page.frame_locator(".wangp-addon-web-view iframe")
        expect(frame.get_by_test_id("resources-view")).to_be_visible(timeout=15000)

        # Shown: the live telemetry poller ticks every 2 s -> at least 3 requests over 4.6 s.
        page.wait_for_timeout(4600)
        assert len(telemetry_calls) >= 3, f"Expected ~2 s telemetry polling in the embedded page, got {len(telemetry_calls)} calls"

        # Another WanGP tab is selected: nothing is polled, although document.visibilityState stays "visible".
        page.evaluate("syncWebViews(false)")
        page.wait_for_timeout(700)
        mark = len(api_calls)
        page.wait_for_timeout(4300)
        assert len(api_calls) == mark, f"Cockpit kept polling while its WanGP tab was hidden: {len(api_calls) - mark} calls"

        # Back on the tab: polling resumes.
        page.evaluate("syncWebViews(true)")
        page.wait_for_timeout(2600)
        assert len(api_calls) - mark >= 1, "Cockpit did not resume polling once its WanGP tab was shown again"

        assert not page_errors, page_errors
    finally:
        context.close()
