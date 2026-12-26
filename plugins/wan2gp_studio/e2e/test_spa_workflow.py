"""Browser E2E for the Stage 5B React Flow Workflow editor.

Runs a real uvicorn server with a fake Session whose jobs implement .done/.result()/.cancel()
so the native graph executor and SSE run stream are exercised end-to-end.
"""
import copy
import json
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse

import httpx
import pytest
from fastapi import FastAPI
from playwright.sync_api import expect, sync_playwright
from PIL import Image
import uvicorn

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_generate import _GenSession, _free_port, MODEL_QWEN  # noqa: E402
from wan2gp_studio.graph import processors as graph_processors  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402

#: The processor catalog shared with the unit and Vitest suites: the E2E server has no WanGP host behind it.
PROCESSOR_CATALOG = Path(TESTS_DIR).parent / "tests" / "fixtures" / "processors" / "catalog_sample.json"


def open_workflow_more(page):
    details = page.get_by_test_id("workflow-more")
    if not details.evaluate("(el) => el.open"):
        details.locator("summary").click()
    return details


class _GraphJob:
    """Fake WanGP job with the .done attribute used by graph executor."""

    def __init__(self, settings, image_dir: str, callbacks) -> None:
        self._settings = settings
        self._image_dir = image_dir
        self._callbacks = callbacks
        self._cancel = False
        self._done = threading.Event()
        self._result = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def done(self) -> bool:
        return self._done.is_set()

    def _progress(self, percent: int, phase: str, status: str) -> None:
        if self._callbacks is not None:
            self._callbacks.on_progress(SimpleNamespace(
                progress=percent, phase=phase, status=status,
                current_step=max(1, percent // 10), total_steps=10, task_index=1, task_count=1,
            ))

    def _sleep(self, seconds: float) -> bool:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self._cancel:
                return True
            time.sleep(0.05)
        return self._cancel

    def _run(self) -> None:
        prompt = str(self._settings.get("prompt", ""))
        if "failgraph" in prompt:  # lets a test stop a run at a chosen node
            self._sleep(0.2)
            self._result = SimpleNamespace(success=False, cancelled=False, errors=["synthetic graph failure"], generated_files=[])
            self._done.set()
            return
        slow = "slowgraph" in prompt
        durations = (2.5, 3.5, 3.0) if slow else (0.25, 0.35, 0.25)
        cancelled = self._sleep(durations[0])
        if not cancelled:
            self._progress(25, "denoising", "Denoising")
            cancelled = self._sleep(durations[1])
        if not cancelled:
            self._progress(80, "decoding", "VAE decoding")
            cancelled = self._sleep(durations[2])
        if cancelled or self._cancel:
            self._result = SimpleNamespace(success=False, cancelled=True, errors=[], generated_files=[])
            self._done.set()
            return
        marker = "".join(ch for ch in prompt[:18] if ch.isalnum()) or "output"
        filename = f"graph_e2e_{marker}_{int(time.time() * 1000)}.png"
        path = os.path.join(self._image_dir, filename)
        Image.new("RGB", (48, 48), (70, 160, 120)).save(path)
        self._progress(100, "complete", "Completed")
        self._result = SimpleNamespace(success=True, cancelled=False, errors=[], generated_files=[path])
        self._done.set()

    def result(self, timeout=None):
        self._done.wait(timeout=timeout or 25)
        return self._result

    def cancel(self):
        self._cancel = True


class _GraphSession(_GenSession):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.submitted: list[dict] = []
        self.media_calls: list[dict] = []
        self._models[MODEL_QWEN]["image_prompt_types_allowed"] = "SE"
        self._metadata[0]["media_inputs"] = {
            "image": {"start": True, "end": True, "reference": False, "control": False},
            "video": {"control": False, "continue": False},
            "audio": {"prompt": False, "reference": False},
        }
        refs_model = {
            "model_type": "fake_flux_refs",
            "name": "Fake Flux Refs",
            "image_outputs": True,
            "flow_shift": True,
            "guidance_max_phases": 1,
            "sample_solvers": [("Euler", "euler")],
            "metadata": {
                "media_inputs": {
                    "image": {"start": False, "end": False, "reference": True, "control": False, "mask": False},
                    "video": {"control": False, "continue": False},
                    "audio": {"prompt": False, "reference": False},
                }
            },
        }
        self._models["fake_flux_refs"] = refs_model
        self._defaults["fake_flux_refs"] = {
            "model_type": "fake_flux_refs",
            "prompt": "",
            "negative_prompt": "",
            "resolution": "1024x1024",
            "num_inference_steps": 4,
            "guidance_scale": 1.0,
            "seed": -1,
            "batch_size": 1,
        }
        self._metadata.append({
            "model_type": "fake_flux_refs",
            "name": "Fake Flux Refs",
            "family": "flux",
            "family_label": "Flux",
            "main_output": ["image"],
            "outputs": ["image"],
            "inputs": ["text", "image"],
            "media_inputs": copy.deepcopy(refs_model["metadata"]["media_inputs"]),
            "capabilities": {"outputs": ["image"], "lora": False},
            "availability": {"available": True, "status": "available"},
        })

    def submit_task(self, settings, callbacks=None):
        self.submitted.append(copy.deepcopy(settings))
        return _GraphJob(settings, self._image_dir, callbacks)

    def submit_media_postprocessing(self, media_source, **kwargs):
        self.media_calls.append({"media_source": media_source, **copy.deepcopy(kwargs)})
        return _GraphJob({"prompt": "postprocess", **kwargs}, self._image_dir, None)


@pytest.fixture(scope="module")
def graph_server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("spa-stage5b-graph")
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
    graph_processors.set_catalog_provider(
        lambda: graph_processors.ProcessorCatalog.from_dict(json.loads(PROCESSOR_CATALOG.read_text(encoding="utf-8")))
    )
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
    yield f"http://127.0.0.1:{port}", root, session
    server.should_exit = True
    thread.join(timeout=10)
    graph_processors.set_catalog_provider(None)


@pytest.fixture(scope="module")
def graph_browser():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception:
            browser = p.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe")
        yield browser
        browser.close()


def test_workflow_editor_stage5b_end_to_end(graph_server_url, graph_browser):
    base_url, _server_root, session = graph_server_url
    context = graph_browser.new_context(viewport={"width": 1720, "height": 1080})
    page = context.new_page()
    page_errors: list[str] = []
    root_api_calls: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def on_request(req):
        parsed = urlparse(req.url)
        if parsed.path.startswith("/api/"):
            root_api_calls.append(req.url)

    page.on("request", on_request)

    try:
        page.goto(f"{base_url}/cockpit/#/workflow")
        expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)
        expect(page.locator(".react-flow")).to_be_visible(timeout=15000)

        # Load built-in template: text -> generate_image + resolution_config -> generate_image.
        page.locator('[data-template-id="t2i-text-config"]').click()
        gen_node = page.locator('.react-flow__node[data-id="gen1"] .wf-node')
        prompt_node = page.locator('.react-flow__node[data-id="prompt1"] .wf-node')
        expect(gen_node).to_be_visible()
        expect(prompt_node).to_be_visible()
        assert page.locator(".react-flow__edge").count() >= 2

        # Edit prompt text node through inspector.
        page.locator('.react-flow__node[data-id="prompt1"] .wf-node-header').click()
        expect(page.get_by_test_id("graph-inspector")).to_have_attribute("data-node-id", "prompt1")
        prompt_input = page.get_by_test_id("inspector-text-input")
        prompt_input.fill("lake workflow e2e 4242")
        expect(prompt_input).to_have_value("lake workflow e2e 4242")

        # Select generation node: ParameterForm + From node badges.
        page.locator('.react-flow__node[data-id="gen1"] .wf-node-header').click()
        inspector = page.get_by_test_id("graph-inspector")
        expect(inspector).to_have_attribute("data-node-type", "generate_image", timeout=15000)
        # Port-level inherited badge for connected prompt input.
        prompt_port_badge = inspector.locator('[data-port="prompt"] [data-state="inherited"]')
        expect(prompt_port_badge).to_have_text("From node")
        expect(page.get_by_test_id("inspector-prompt-textarea")).to_be_disabled()

        # ParameterForm inherited field from connected resolution_config port.
        res_field = inspector.locator('[data-field="resolution"]')
        expect(res_field).to_have_attribute("data-status", "inherited", timeout=20000)
        expect(res_field.locator('[data-state="inherited"]')).to_have_text("From node")
        expect(res_field.locator("select, input").first).to_be_disabled()
        expect(res_field.locator('[data-action="reset-field"]')).to_have_count(0)

        # 3D Pose & Camera in nodeParams mode: poseCamera stored in params.poseCamera, image_start in params.image_start.
        page.get_by_test_id("inspector-open-pose").click()
        modal = page.get_by_test_id("pose-modal")
        expect(modal).to_be_visible(timeout=20000)
        expect(page.locator('[data-testid="pose-viewport"] canvas')).to_be_visible(timeout=20000)
        page.wait_for_timeout(800)
        for _ in range(6):
            page.get_by_test_id("pose-apply").click()
            try:
                expect(modal).to_be_hidden(timeout=4000)
                break
            except AssertionError:
                if "renderer is not ready" not in modal.inner_text():
                    raise
                page.wait_for_timeout(700)
        else:
            raise AssertionError(f"Pose modal did not apply: {modal.inner_text()}")
        page.wait_for_timeout(200)

        # Server-side validation via button.
        open_workflow_more(page)
        page.get_by_test_id("workflow-validate").click()
        expect(page.get_by_test_id("workflow-validation-report")).to_have_attribute("data-ok", "true", timeout=15000)

        # Run through POST /api/graph/runs and SSE updates.
        page.get_by_test_id("workflow-run").click()
        run_status = page.get_by_test_id("graph-run-status")
        expect(run_status).to_have_attribute("data-status", "completed", timeout=45000)
        expect(gen_node).to_have_attribute("data-node-status", "done")
        expect(gen_node.locator(".wf-node-output")).to_contain_text(".png")
        assert page.get_by_test_id("graph-run-outputs").locator(".wf-run-file").count() >= 1
        assert session.submitted, "graph run never called session.submit_task"
        assert session.submitted[-1].get("prompt") == "lake workflow e2e 4242"
        assert "poseCamera" not in session.submitted[-1]
        assert str(session.submitted[-1].get("image_start", "")).endswith(".png")

        # Repeat from current run -> new run id, completes again.
        first_run_id = run_status.get_attribute("data-run-id")
        assert first_run_id
        open_workflow_more(page)
        page.get_by_test_id("workflow-repeat").click()
        page.wait_for_function(
            f"document.querySelector('[data-testid=\"graph-run-status\"]').getAttribute('data-run-id') !== '{first_run_id}'",
            timeout=15000,
        )
        expect(run_status).to_have_attribute("data-status", "completed", timeout=45000)

        # Save -> verify poseCamera persisted in graph JSON -> New -> Open restores canvas.
        page.get_by_test_id("workflow-save").click()
        saved_item = page.locator(".wf-library-item[data-workflow-slug]").first
        expect(saved_item).to_be_visible(timeout=15000)
        slug = saved_item.get_attribute("data-workflow-slug")
        assert slug
        saved_payload = httpx.get(f"{base_url}/cockpit/api/graph/workflows/{slug}", timeout=10).json()
        gen_ir = next(n for n in saved_payload["graph"]["nodes"] if n["id"] == "gen1")
        assert isinstance(gen_ir["params"].get("poseCamera"), dict)
        assert gen_ir["params"]["poseCamera"]["version"] == 1

        page.get_by_role("button", name="New", exact=True).click()
        expect(page.locator(".wf-node")).to_have_count(0)
        saved_item.locator("button").first.click()
        expect(page.locator('.react-flow__node[data-id="gen1"] .wf-node')).to_be_visible(timeout=15000)

        # Cancel on a slow prompt -> status cancelled.
        page.locator('.react-flow__node[data-id="prompt1"] .wf-node-header').click()
        page.get_by_test_id("inspector-text-input").fill("slowgraph cancel check")
        prev_run_id = page.get_by_test_id("graph-run-status").get_attribute("data-run-id") or ""
        page.get_by_test_id("workflow-run").click()
        page.wait_for_function(
            "document.querySelector('[data-testid=\"graph-run-status\"]').getAttribute('data-status') === 'running'",
            timeout=15000,
        )
        assert page.get_by_test_id("graph-run-status").get_attribute("data-run-id") != prev_run_id
        # Allow at least one denoising step to start so the job is genuinely running.
        page.wait_for_timeout(500)
        page.get_by_test_id("workflow-cancel").click()
        expect(page.get_by_test_id("graph-run-status")).to_have_attribute("data-status", "cancelled", timeout=30000)

        # Import JSON with partial report (unsupported ComfyUI class listed).
        comfy_payload = {
            "nodes": [
                {"id": 1, "type": "text", "pos": [0, 0], "mode": 0, "widgets_values": ["imported hello"], "inputs": [], "outputs": []},
                {"id": 2, "type": "KSampler", "pos": [300, 0], "mode": 0, "widgets_values": [], "inputs": [], "outputs": []},
            ],
            "links": [],
        }
        # Dirty canvas guard: dismissing the confirm keeps the current graph; accepting discards it.
        expect(page.locator(".react-flow__node").first).to_be_visible()
        before_guard_count = page.locator(".react-flow__node").count()
        page.get_by_role("button", name="New", exact=True).click()
        guard_dialog = page.get_by_role("dialog")
        expect(guard_dialog).to_contain_text("Discard unsaved changes?")
        guard_dialog.get_by_role("button", name="Keep editing").click()
        expect(page.get_by_role("dialog")).to_have_count(0)
        expect(page.locator(".react-flow__node")).to_have_count(before_guard_count)

        page.get_by_test_id("workflow-import-input").set_input_files({
            "name": "mixed-comfy.json",
            "mimeType": "application/json",
            "buffer": json.dumps(comfy_payload).encode("utf-8"),
        })
        import_guard = page.get_by_role("dialog")
        expect(import_guard).to_contain_text("Discard unsaved changes?", timeout=15000)
        import_guard.get_by_role("button", name="Discard and continue").click()
        report_box = page.get_by_test_id("workflow-import-report")
        expect(report_box).to_be_visible(timeout=15000)
        expect(report_box).to_contain_text("(partial)")
        expect(report_box).to_contain_text("ComfyUI export stays lossless")
        expect(report_box.locator('[data-testid="import-unsupported-item"]')).to_contain_text("KSampler")
        expect(page.locator(".wf-node")).to_have_count(1)

        # Preserved unsupported ComfyUI node panel appears and survives removal test.
        unsup_panel = page.get_by_test_id("workflow-unsupported-panel")
        expect(unsup_panel).to_be_visible(timeout=10000)
        expect(unsup_panel.locator('[data-testid="workflow-unsupported-item"]')).to_have_count(1)
        expect(unsup_panel).to_contain_text("KSampler")
        unsup_panel.locator("[data-remove-unsupported]").first.click()
        expect(unsup_panel).to_be_hidden(timeout=5000)

        assert page_errors == [], f"Page errors: {page_errors}"
        assert root_api_calls == [], f"Requests leaked to root /api/: {root_api_calls[:5]}"
    finally:
        context.close()


def test_workflow_model_aware_ports_sync_and_edge_pruning(graph_server_url, graph_browser):
    base_url, _server_root, _session = graph_server_url
    # Save a workflow wiring input_image -> generate_image.image_start for MODEL_QWEN (SE model).
    seeded_graph = {
        "schema": "wan2gp-studio-graph",
        "version": 1,
        "name": "Model Aware Ports E2E",
        "nodes": [
            {"id": "img1", "type": "input_image", "title": "Input Image", "enabled": True, "position": {"x": 80, "y": 140}, "params": {"path": ""}},
            {"id": "gen1", "type": "generate_image", "title": "Generate Image", "enabled": True, "position": {"x": 420, "y": 140}, "params": {"model_type": MODEL_QWEN, "prompt": "port check"}},
        ],
        "edges": [
            {"id": "e1", "source": {"node": "img1", "port": "image"}, "target": {"node": "gen1", "port": "image_start"}},
        ],
    }
    saved = httpx.post(f"{base_url}/cockpit/api/graph/workflows", json={"graph": seeded_graph, "name": "Model Aware Ports E2E"}, timeout=10)
    assert saved.status_code == 200, saved.text
    slug = saved.json()["slug"]

    context = graph_browser.new_context(viewport={"width": 1720, "height": 1080})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        page.goto(f"{base_url}/cockpit/#/workflow")
        expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)
        page.locator(f'.wf-library-item[data-workflow-slug="{slug}"] button').first.click()

        gen_node = page.locator('.react-flow__node[data-id="gen1"]')
        expect(gen_node).to_be_visible(timeout=15000)
        # MODEL_QWEN has image_prompt_types_allowed="SE": image_start + image_end visible; image_guide + image_refs absent.
        expect(gen_node.locator('[data-handleid="image_start"]')).to_have_count(1)
        expect(gen_node.locator('[data-handleid="image_end"]')).to_have_count(1)
        expect(gen_node.locator('[data-handleid="image_guide"]')).to_have_count(0)
        expect(gen_node.locator('[data-handleid="image_refs"]')).to_have_count(0)
        assert page.locator(".react-flow__edge").count() == 1

        # Open Inspector on gen1 and verify Input ports match the model.
        gen_node.locator(".wf-node-header").click()
        inspector = page.get_by_test_id("graph-inspector")
        expect(inspector).to_have_attribute("data-node-id", "gen1", timeout=10000)
        expect(inspector.locator('[data-port="image_start"]')).to_have_count(1)
        expect(inspector.locator('[data-port="image_end"]')).to_have_count(1)
        expect(inspector.locator('[data-port="image_guide"]')).to_have_count(0)
        expect(inspector.locator('[data-port="image_refs"]')).to_have_count(0)

        # Switch model to fake_flux_refs (reference=True, start=False, end=False, control=False).
        page.get_by_test_id("inspector-model-select").select_option("fake_flux_refs")

        # Ports update live on both card and inspector, and the incompatible image_start edge is pruned.
        expect(gen_node.locator('[data-handleid="image_refs"]')).to_have_count(1, timeout=10000)
        expect(gen_node.locator('[data-handleid="image_start"]')).to_have_count(0)
        expect(gen_node.locator('[data-handleid="image_end"]')).to_have_count(0)
        expect(gen_node.locator('[data-handleid="image_guide"]')).to_have_count(0)
        expect(inspector.locator('[data-port="image_refs"]')).to_have_count(1)
        expect(inspector.locator('[data-port="image_start"]')).to_have_count(0)
        assert page.locator(".react-flow__edge").count() == 0

        # Backend validation agrees with the updated graph.
        open_workflow_more(page)
        page.get_by_test_id("workflow-validate").click()
        expect(page.get_by_test_id("workflow-validation-report")).to_have_attribute("data-ok", "true", timeout=15000)

        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()

