"""E2E for Stage 7: client sse.ts manual restart against live server and <1025px breakpoint."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import FileResponse
from playwright.sync_api import expect, sync_playwright
import uvicorn

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_workflow import _GraphSession, MODEL_QWEN  # noqa: E402
from test_spa_generate import _free_port  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402


@pytest.fixture(scope="module")
def cutover_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-stage7-cutover")
    for sub in ("images", "videos", "audio"):
        (root / sub).mkdir()
    frontend_dir = Path(PLUGIN_DIR) / "frontend"
    bundle_out = root / "sse-bundle.js"
    # npm creates ".cmd" shims on Windows and extension-less links elsewhere.
    bundler_cmd = frontend_dir / "node_modules" / ".bin" / ("rolldown.cmd" if os.name == "nt" else "rolldown")
    subprocess.run(
        f'"{bundler_cmd}" "{frontend_dir / "src" / "api" / "sse.ts"}" --format esm --platform browser --file "{bundle_out}"',
        shell=True,
        check=True,
        cwd=str(frontend_dir),
    )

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
    session = _GraphSession(root)
    plugin._get_session = lambda: session

    outer = FastAPI()

    @outer.get("/__test_assets/sse.js", include_in_schema=False)
    def _serve_sse_bundle():
        return FileResponse(str(bundle_out), media_type="text/javascript")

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
    yield f"http://127.0.0.1:{port}", session
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def cutover_browser():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def test_client_sse_ts_manual_restart_live(cutover_server_url, cutover_browser):
    base_url, _session = cutover_server_url
    graph = {
        "schema": "wan2gp-studio-graph",
        "version": 1,
        "name": "Browser SSE resume graph",
        "nodes": [
            {"id": "g1", "type": "generate_image", "title": "G1", "enabled": True, "position": {"x": 0, "y": 0}, "params": {"model_type": MODEL_QWEN, "prompt": "sse browser run"}},
            {"id": "g2", "type": "generate_image", "title": "G2", "enabled": True, "position": {"x": 260, "y": 0}, "params": {"model_type": MODEL_QWEN, "prompt": "sse browser second"}},
        ],
        "edges": [],
    }
    run_id = httpx.post(f"{base_url}/cockpit/api/graph/runs", json={"graph": graph}, timeout=20).json()["run_id"]

    context = cutover_browser.new_context(viewport={"width": 1400, "height": 900})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        page.goto(f"{base_url}/cockpit/#/queue")
        expect(page.get_by_test_id("queue-view")).to_be_visible(timeout=15000)

        result = page.evaluate(
            """async ({ runId }) => {
                const mod = await import('/__test_assets/sse.js');
                const urls = [];
                const sockets = [];
                const receivedIds = [];
                let endCount = 0;
                window.__sseLiveSockets = sockets;
                let closedByUs = false;

                return await new Promise((resolve) => {
                    const timer = setTimeout(() => {
                        resolve({ timedOut: true, urls, receivedIds, endCount });
                    }, 45000);

                    const closeFn = mod.connectSseWithFactory(
                        `graph/runs/${runId}/events`,
                        {
                            reconnectMs: 120,
                            onMessage: (msg) => {
                                receivedIds.push(msg.id);
                                // Drop the live socket after the 4th event to force sse.ts manual reconnect.
                                if (receivedIds.length === 4 && sockets.length === 1) {
                                    const active = sockets[0];
                                    active.close();
                                    if (active.onerror) active.onerror(new Event('error'));
                                }
                            },
                            onEnd: () => {
                                endCount += 1;
                                clearTimeout(timer);
                                window.__sseCountAtEnd = sockets.length;
                                resolve({ timedOut: false, urls, receivedIds, endCount });
                            },
                        },
                        (url) => {
                            urls.push(url);
                            const es = new EventSource(url);
                            sockets.push(es);
                            return es;
                        },
                    );
                    void closedByUs;
                    void closeFn;
                });
            }""",
            {"runId": run_id},
        )

        assert not result.get("timedOut"), f"SSE did not end in time: {result}"
        assert result["endCount"] == 1
        urls = result["urls"]
        ids = result["receivedIds"]
        assert len(urls) >= 2, f"Expected reconnect with cursor, got {urls}"
        assert "cursor=0" in urls[0]
        # Second connection must pass the cursor of the last event seen before the drop.
        last_before_drop = ids[3]
        assert urls[1].endswith(f"cursor={last_before_drop}"), f"Unexpected reconnect URL {urls[1]} vs cursor {last_before_drop}"

        # Full authoritative event id list from server with cursor=0.
        full_text = httpx.get(f"{base_url}/cockpit/api/graph/runs/{run_id}/events?cursor=0", timeout=30).text
        full_ids = [
            int(line[3:].strip())
            for line in full_text.splitlines()
            if line.startswith("id:")
        ]
        assert ids == full_ids, f"SSE resume mismatch: browser got {ids}, server has {full_ids}"
        assert len(ids) == len(set(ids)), "Duplicate ids in client sse.ts stream"

        # After server `end` no further sockets are opened.
        count_at_end = page.evaluate("window.__sseCountAtEnd")
        page.wait_for_timeout(1200)
        assert page.evaluate("window.__sseLiveSockets.length") == count_at_end
        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()


def test_breakpoint_under_1025_views(cutover_server_url, cutover_browser):
    base_url, _session = cutover_server_url
    context = cutover_browser.new_context(viewport={"width": 960, "height": 950})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    try:
        for width in (960, 800):
            page.set_viewport_size({"width": width, "height": 950})

            page.goto(f"{base_url}/cockpit/#/generate")
            run_btn = page.get_by_test_id("generate-run")
            expect(run_btn).to_be_visible(timeout=20000)
            box = run_btn.bounding_box()
            assert box and box["x"] >= 0 and box["x"] + box["width"] <= width + 1
            sw = page.evaluate("document.documentElement.scrollWidth")
            assert sw <= width, f"Horizontal overflow on Generate at {width}px: scrollWidth={sw}"

            page.goto(f"{base_url}/cockpit/#/workflow")
            expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)
            page.locator('[data-template-id="t2i-text-config"]').click()
            expect(page.locator(".react-flow")).to_be_visible(timeout=15000)
            expect(page.locator('.wf-panel[aria-label="Inspector and run status"]')).to_be_visible()
            expect(page.locator(".react-flow")).to_be_visible()
            wf_run = page.get_by_test_id("workflow-run")
            expect(wf_run).to_be_visible()
            box_wf = wf_run.bounding_box()
            assert box_wf and box_wf["x"] >= 0 and box_wf["x"] + box_wf["width"] <= width + 1
            # Inspector remains attached and editable on narrow screen.
            expect(page.locator('.wf-node[data-node-type="generate_image"]').first).to_be_visible()
            page.locator('.react-flow__node[data-id="gen1"] .wf-node-header').click()
            expect(page.get_by_test_id("graph-inspector")).to_have_attribute("data-node-id", "gen1")
            sw_wf = page.evaluate("document.documentElement.scrollWidth")
            assert sw_wf <= width, f"Horizontal overflow on Workflow at {width}px: scrollWidth={sw_wf}"

            page.goto(f"{base_url}/cockpit/#/queue")
            expect(page.get_by_test_id("queue-view")).to_be_visible(timeout=15000)
            sw_q = page.evaluate("document.documentElement.scrollWidth")
            assert sw_q <= width, f"Horizontal overflow on Queue at {width}px: scrollWidth={sw_q}"

            page.goto(f"{base_url}/cockpit/#/gallery")
            expect(page.get_by_test_id("media-center-view")).to_be_visible(timeout=15000)
            expect(page.get_by_test_id("mc-scroll")).to_be_visible()
            sw_mc = page.evaluate("document.documentElement.scrollWidth")
            assert sw_mc <= width, f"Horizontal overflow on Media Center at {width}px: scrollWidth={sw_mc}"

        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()
