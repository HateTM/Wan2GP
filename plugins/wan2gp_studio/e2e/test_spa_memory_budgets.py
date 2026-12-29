"""Memory budget verification (plan §11) on real Chromium via psutil + CDP GC.

Checks structural leak guards (no WebGL on cold start, no iframe duplication in
Workflow, bounded DOM and GC-stable JS heap in Media Center) and prints actual
renderer WorkingSet / JS heap figures for comparison with plan targets.
"""
import io
import json
import os
import re
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import psutil
import pytest
from fastapi import FastAPI
from PIL import Image
from playwright.sync_api import expect, sync_playwright
import uvicorn

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_workflow import _GraphSession, MODEL_QWEN  # noqa: E402
from test_spa_generate import _free_port  # noqa: E402
from test_spa_pose_camera import _PoseSession  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402


def _tiny_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (90, 120, 200)).save(buf, format="PNG")
    return buf.getvalue()


def _renderer_pids_set() -> set[int]:
    out = set()
    for proc in psutil.process_iter(["cmdline"]):
        try:
            cmd = proc.info["cmdline"] or []
            if "--type=renderer" in cmd:
                out.add(proc.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return out


def _renderer_pids_new(before_pids: set[int]) -> list[int]:
    return sorted(_renderer_pids_set() - before_pids)


def _renderer_working_set_mb(pids: list[int]) -> float:
    total = 0
    for pid in pids:
        try:
            total += psutil.Process(pid).memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return total / (1024 * 1024)


@pytest.fixture(scope="module")
def mem_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-stage7-mem")
    for sub in ("images", "videos", "audio"):
        (root / sub).mkdir()
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(root / "images"),
        "save_path": str(root / "videos"),
        "audio_save_path": str(root / "audio"),
        "workspaces_dir": str(root / "workspaces"),
    }
    plugin.get_resolution_choices = lambda current, md=None: ([("1024x1024", "1024x1024")], current or "1024x1024")
    session = _GraphSession(root)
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


def test_memory_budgets_stage7(mem_server_url):
    base_url, _root = mem_server_url
    tiny_png = _tiny_png_bytes()

    with sync_playwright() as p:
        before_pids = _renderer_pids_set()
        try:
            browser = p.chromium.launch(headless=True, args=["--js-flags=--expose-gc"])
        except Exception:
            browser = p.chromium.launch(
                executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe",
                headless=True,
                args=["--js-flags=--expose-gc"],
            )
        context = browser.new_context(viewport={"width": 1500, "height": 950})
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        cdp = context.new_cdp_session(page)
        cdp.send("Performance.enable")

        def gc_heap_mb() -> float:
            cdp.send("HeapProfiler.collectGarbage")
            page.wait_for_timeout(150)
            heap = float(page.evaluate("performance.memory.usedJSHeapSize"))
            return heap / (1024 * 1024)

        def renderer_mb() -> float:
            pids = _renderer_pids_new(before_pids)
            return _renderer_working_set_mb(pids)

        try:
            # 1. Cold start Generate: no 3D WebGL canvas, no modal mounted.
            page.goto(f"{base_url}/cockpit/#/generate")
            expect(page.get_by_test_id("generate-current-model")).to_contain_text("qwen", timeout=20000)
            page.wait_for_timeout(2000)
            gen_rss_mb = renderer_mb()
            gen_heap_mb = gc_heap_mb()
            assert gen_rss_mb > 0 and gen_heap_mb > 0, "Failed to measure renderer WorkingSet or JS heap"
            assert page.locator("canvas").count() == 0, "Unexpected WebGL/2D canvas on cold Generate"
            assert page.get_by_test_id("pose-modal").count() == 0
            print(
                f"\n[memory-budget] Cold Generate: renderer WorkingSet ~ {gen_rss_mb:.1f} MiB (plan target 120-180), "
                f"JS heap after GC {gen_heap_mb:.1f} MiB"
            )

            # 2. Workflow with 30 nodes imported via UI.
            wf_nodes = []
            for i in range(15):
                wf_nodes.append({
                    "id": f"t{i}", "type": "text", "title": f"Text {i}", "enabled": True,
                    "position": {"x": (i % 5) * 260, "y": (i // 5) * 140},
                    "params": {"text": f"prompt number {i}"},
                })
            for i in range(15):
                wf_nodes.append({
                    "id": f"g{i}", "type": "generate_image", "title": f"Gen {i}", "enabled": True,
                    "position": {"x": (i % 5) * 260 + 40, "y": 500 + (i // 5) * 160},
                    "params": {"model_type": MODEL_QWEN, "prompt": f"gen {i}"},
                })
            wf_payload = {"schema": "wan2gp-studio-graph", "version": 1, "name": "30-node memory check", "nodes": wf_nodes, "edges": []}
            page.goto(f"{base_url}/cockpit/#/workflow")
            expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)
            page.get_by_test_id("workflow-import-input").set_input_files({
                "name": "wf30.json",
                "mimeType": "application/json",
                "buffer": json.dumps(wf_payload).encode("utf-8"),
            })
            expect(page.locator(".wf-node")).to_have_count(30, timeout=15000)
            page.wait_for_timeout(2000)
            wf_rss_mb = renderer_mb()
            wf_heap_mb = gc_heap_mb()
            assert page.locator("iframe").count() == 0, "Workflow must not create iframe contexts"
            assert page.locator(".pf-field").count() == 0, "ParameterForm should mount only in inspector for a selected node"
            print(
                f"[memory-budget] Workflow (30 nodes): renderer WorkingSet ~ {wf_rss_mb:.1f} MiB (plan target 140-220), "
                f"JS heap after GC {wf_heap_mb:.1f} MiB"
            )

            # 3. Media Center with 2400 virtual items: window cache + virtual DOM.
            def serve_media(route):
                query = parse_qs(urlparse(route.request.url).query)
                offset = int(query.get("offset", ["0"])[0])
                limit = int(query.get("limit", ["200"])[0])
                items = []
                for idx in range(offset, min(2400, offset + limit)):
                    items.append({
                        "id": f"fake-{idx}", "kind": "image", "name": f"render_{idx:04d}.png",
                        "path": f"C:/fake/render_{idx:04d}.png", "size": 1024, "mtime": 1000000 + idx,
                        "width": 64, "height": 64, "model": MODEL_QWEN,
                    })
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"items": items, "total": 2400}))

            page.route(re.compile(r"/cockpit/api/media\?"), serve_media)
            page.route(
                re.compile(r"/cockpit/api/media/[^/?]+/thumbnail"),
                lambda r: r.fulfill(status=200, content_type="image/png", body=tiny_png),
            )
            page.goto(f"{base_url}/cockpit/#/gallery")
            expect(page.get_by_test_id("mc-scroll")).to_be_visible(timeout=20000)
            page.wait_for_timeout(800)
            base_heap_mc = gc_heap_mb()

            for target_top in (0, 60000, 180000, 360000, 60000, 300000, 12000):
                page.get_by_test_id("mc-scroll").evaluate(
                    f"(el) => {{ el.scrollTop = {target_top}; el.dispatchEvent(new Event('scroll')); }}"
                )
                page.wait_for_timeout(350)
                visible_cards = page.locator('[data-testid="mc-card"]').count()
                assert visible_cards <= 80, f"Too many DOM cards mounted: {visible_cards}"

            page.wait_for_timeout(600)
            end_heap_mc = gc_heap_mb()
            dom_cards_final = page.locator('[data-testid="mc-card"]').count()
            print(
                f"[memory-budget] Media Center (2400 files): DOM cards {dom_cards_final}, "
                f"JS heap after GC before/after scrolling {base_heap_mc:.1f} -> {end_heap_mc:.1f} MiB"
            )
            assert abs(end_heap_mc - base_heap_mc) < 40.0, (
                f"JS heap grew linearly after windowed scrolling: {base_heap_mc} -> {end_heap_mc}"
            )

            assert page_errors == [], f"Page errors: {page_errors}"
        finally:
            context.close()
            browser.close()


@pytest.fixture(scope="module")
def pose_mem_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-pose-mem")
    for sub in ("images", "videos", "audio"):
        (root / sub).mkdir()
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "image_save_path": str(root / "images"),
        "save_path": str(root / "videos"),
        "audio_save_path": str(root / "audio"),
        "workspaces_dir": str(root / "workspaces"),
    }
    plugin.get_resolution_choices = lambda current, md=None: ([("1024x1024", "1024x1024")], current or "1024x1024")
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
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def _nvidia_used_mib():
    try:
        import subprocess
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True, timeout=5,
        )
        return int(out.splitlines()[0])
    except Exception:
        return None


def _chrome_gpu_session(context, page, browser_cdp):
    """Capture Chrome GPU-process allocation via CDP tracing memory-infra."""
    events = []
    cdp = context.new_cdp_session(page)
    cdp.send("Performance.enable")

    gpu_pid = next((p["id"] for p in browser_cdp.send("SystemInfo.getProcessInfo")["processInfo"]
                    if p["type"] == "GPU"), None)

    def collect(event):
        for row in event.get("value", []):
            allocators = row.get("args", {}).get("dumps", {}).get("allocators", {})
            if "gpu" in allocators:
                events.append((row["pid"], allocators["gpu"]["attrs"]))

    browser_cdp.on("Tracing.dataCollected", collect)

    def gpu_mib():
        if gpu_pid is None:
            return None
        events.clear()
        done = threading.Event()
        browser_cdp.on("Tracing.tracingComplete", lambda _event: done.set())
        browser_cdp.send("Tracing.start", {
            "categories": "-*,disabled-by-default-memory-infra",
            "transferMode": "ReportEvents",
        })
        ok = browser_cdp.send("Tracing.requestMemoryDump", {"levelOfDetail": "detailed"}).get("success")
        browser_cdp.send("Tracing.end")
        deadline = time.time() + 20
        while not done.is_set() and time.time() < deadline:
            page.wait_for_timeout(50)
        if not ok or not done.is_set():
            return None
        size = next((attrs["size"]["value"] for pid, attrs in events if pid == gpu_pid), None)
        return int(size, 16) / 2**20 if size else None

    return cdp, gpu_mib


def test_pose_modal_60_cycles_release_webgl(pose_mem_server_url):
    base = pose_mem_server_url
    with sync_playwright() as p:
        before_pids = _renderer_pids_set()
        try:
            browser = p.chromium.launch(headless=True, args=["--js-flags=--expose-gc"])
        except Exception:
            browser = p.chromium.launch(
                executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe",
                headless=True,
                args=["--js-flags=--expose-gc"],
            )
        context = browser.new_context(viewport={"width": 1500, "height": 950})
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        browser_cdp = browser.new_browser_cdp_session()
        cdp, chrome_gpu_mib = _chrome_gpu_session(context, page, browser_cdp)

        def heap_mib():
            cdp.send("HeapProfiler.collectGarbage")
            page.wait_for_timeout(120)
            return float(page.evaluate("performance.memory.usedJSHeapSize")) / (1024 * 1024)

        def renderer_rss_mib():
            return _renderer_working_set_mb(_renderer_pids_new(before_pids))

        try:
            page.goto(f"{base}/cockpit/#/generate")
            expect(page.get_by_test_id("generate-current-model")).to_have_text(MODEL_QWEN, timeout=20000)
            open_button = page.get_by_test_id("open-pose-general")
            expect(open_button).to_be_enabled(timeout=20000)

            open_button.click()
            expect(page.get_by_test_id("pose-modal")).to_be_visible(timeout=20000)
            expect(page.locator('[data-testid="pose-viewport"] canvas')).to_have_count(1)
            page.wait_for_timeout(300)
            page.get_by_test_id("pose-close").click()
            expect(page.get_by_test_id("pose-modal")).to_be_hidden(timeout=10000)
            page.wait_for_timeout(250)

            base_heap, base_rss = heap_mib(), renderer_rss_mib()
            base_gpu = chrome_gpu_mib()
            base_nvidia = _nvidia_used_mib()
            cycles = 60
            gpu_samples = []
            rss_samples = []
            heap_samples = []
            for index in range(cycles):
                open_button.click()
                expect(page.get_by_test_id("pose-modal")).to_be_visible(timeout=20000)
                canvas = page.locator('[data-testid="pose-viewport"] canvas')
                expect(canvas).to_have_count(1)
                page.wait_for_function("window.__studioPoseDiagnostics?.activeCanvases === 1")
                page.wait_for_timeout(120)
                page.get_by_test_id("pose-close").click()
                expect(page.get_by_test_id("pose-modal")).to_be_hidden(timeout=10000)
                expect(canvas).to_have_count(0)
                page.wait_for_timeout(120)
                diag = page.evaluate("window.__studioPoseDiagnostics")
                assert diag["activeCanvases"] == 0 and diag["lastContextLost"], diag
                assert diag["mounts"] == diag["unmounts"] == index + 2, diag
                assert diag["geometries"] == 0 and diag["textures"] == 0, diag
                if (index + 1) % 10 == 0:
                    gpu_samples.append(chrome_gpu_mib())
                    rss_samples.append(round(renderer_rss_mib(), 1))
                    heap_samples.append(round(heap_mib(), 1))
            page.wait_for_timeout(400)
            diag_end = page.evaluate("window.__studioPoseDiagnostics")
            end_heap, end_rss = heap_mib(), renderer_rss_mib()
            end_gpu = chrome_gpu_mib()
            end_nvidia = _nvidia_used_mib()
            print(
                f"\n[pose-budget] 60 open/close cycles: contexts=0 geometries={diag_end['geometries']} "
                f"textures={diag_end['textures']} mounts={diag_end['mounts']} unmounts={diag_end['unmounts']} "
                f"JS heap {base_heap:.1f}->{end_heap:.1f} MiB, renderer RSS {base_rss:.1f}->{end_rss:.1f} MiB, "
                f"Chrome GPU {base_gpu}->{end_gpu} MiB (samples={len(gpu_samples)}), "
                f"nvidia-smi used {base_nvidia}->{end_nvidia} MiB\n"
                f"[pose-budget] RSS samples={rss_samples} heap samples={heap_samples} GPU samples={gpu_samples}"
            )
            assert diag_end["activeCanvases"] == 0
            assert diag_end["mounts"] == diag_end["unmounts"] == 61
            assert diag_end["geometries"] == 0 and diag_end["textures"] == 0
            assert end_heap - base_heap < 20.0, f"JS heap grew: {base_heap} -> {end_heap}"
            # Chromium/ANGLE retain a one-time native WebGL cache in the renderer process; a per-cycle
            # plugin leak would keep growing. Require the second half of the run to plateau.
            assert len(rss_samples) >= 4, rss_samples
            assert max(rss_samples[-3:]) - min(rss_samples[-3:]) < 40.0, f"Renderer RSS not plateaued: {rss_samples}"
            assert end_rss <= max(rss_samples) + 40.0, f"Renderer RSS grew after plateau: {rss_samples} -> {end_rss}"
            if base_gpu is not None and end_gpu is not None:
                assert end_gpu - base_gpu <= 128.0, f"Chrome GPU grew: {base_gpu} -> {end_gpu}"
            assert page_errors == [], f"Page errors: {page_errors}"
        finally:
            context.close()
            browser.close()
