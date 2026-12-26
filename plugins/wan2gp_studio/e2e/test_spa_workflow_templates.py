"""Browser E2E for the starter template picker (UX-001): templates adapted to the session's models, one click to the canvas."""
import os
import sys

import httpx
from playwright.sync_api import expect  # noqa: F401 - pytest fixtures come from test_spa_workflow

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_workflow import MODEL_QWEN, graph_browser, graph_server_url, open_workflow_more  # noqa: E402, F401 - pytest fixtures


def test_template_picker_adapts_to_models_and_loads_in_one_click(graph_server_url, graph_browser):  # noqa: F811 - pytest fixtures
    base_url, _server_root, _session = graph_server_url
    served = httpx.get(f"{base_url}/cockpit/api/graph/templates", timeout=10).json()
    by_id = {t["id"]: t for t in served}
    assert len(served) == 12
    assert by_id["pipe-image-edit"]["models"] == {"gen1": MODEL_QWEN}  # bound to the session's only image model
    assert by_id["pipe-image-edit"]["ready"] is True
    assert by_id["pipe-audio-music"]["ready"] is False and "audio generation model" in by_id["pipe-audio-music"]["missing"][0]

    context = graph_browser.new_context(viewport={"width": 1720, "height": 1080})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        page.goto(f"{base_url}/cockpit/#/workflow")
        expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)

        # Empty canvas offers the picker; it opens lazy-loaded.
        expect(page.get_by_test_id("workflow-empty-state")).to_be_visible(timeout=15000)
        expect(page.locator(".react-flow__minimap")).to_have_count(0)
        expect(page.get_by_test_id("workflow-import-btn")).to_be_hidden()
        page.get_by_test_id("workflow-more").locator("summary").click()
        expect(page.get_by_test_id("workflow-import-btn")).to_be_visible()
        page.get_by_test_id("workflow-more").locator("summary").click()
        expect(page.locator(".react-flow__node")).to_have_count(0)
        run_button = page.get_by_test_id("workflow-run")
        expect(run_button).to_be_disabled()
        open_workflow_more(page)
        expect(page.get_by_test_id("workflow-validate")).to_be_enabled()
        expect(page.get_by_test_id("workflow-save")).to_be_enabled()
        page.get_by_test_id("workflow-validate").click()
        expect(page.get_by_test_id("workflow-validation-report")).to_contain_text("Empty draft")
        expect(run_button).to_be_disabled()
        empty = {"schema": "wan2gp-studio-graph", "nodes": [], "edges": []}
        rejected = httpx.post(f"{base_url}/cockpit/api/graph/runs", json={"graph": empty}, timeout=10)
        assert rejected.status_code == 400
        assert "Add a node" in rejected.text
        expect(run_button).to_have_attribute("title", "Add a node or choose a template to start")
        page.get_by_test_id("workflow-empty-add-node").click()
        expect(page.get_by_test_id("workflow-node-search")).to_be_focused()
        expect(page.get_by_test_id("workflow-empty-state")).to_be_visible()
        expect(page.get_by_test_id("workflow-run")).to_be_disabled()
        page.get_by_test_id("workflow-empty-templates").click()
        picker = page.get_by_test_id("workflow-template-picker")
        expect(picker).to_be_visible(timeout=10000)
        expect(page.get_by_test_id("workflow-template-search")).to_be_focused()
        for _ in range(25):
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement?.closest('[data-testid=\"workflow-template-picker\"]') !== null")
        page.keyboard.press("Escape")
        expect(picker).to_be_hidden()
        expect(page.get_by_test_id("workflow-empty-templates")).to_be_focused()
        page.get_by_test_id("workflow-empty-templates").click()
        expect(picker).to_be_visible(timeout=10000)
        expect(picker.get_by_test_id("workflow-template-replaces")).to_have_count(0)
        expect(picker.get_by_test_id("workflow-template-card")).to_have_count(12)
        expect(picker.get_by_test_id("workflow-template-tab-all")).to_have_attribute("aria-pressed", "true")

        # Category filters and search narrow the grid.
        page.get_by_test_id("workflow-template-tab-pipelines").click()
        expect(picker.get_by_test_id("workflow-template-tab-pipelines")).to_have_attribute("aria-pressed", "true")
        expect(picker.get_by_test_id("workflow-template-tab-all")).to_have_attribute("aria-pressed", "false")
        cards = picker.get_by_test_id("workflow-template-card")
        expect(cards).to_have_count(6)
        for index in range(6):
            assert cards.nth(index).get_attribute("data-template-id").startswith("pipe-")
        page.get_by_test_id("workflow-template-search").fill("music")
        expect(cards).to_have_count(1)
        expect(cards.first).to_have_attribute("data-ready", "false")
        expect(cards.first).to_contain_text("Not ready")
        expect(cards.first).to_contain_text("audio generation model")
        page.get_by_test_id("workflow-template-search").fill("no such template")
        expect(picker.get_by_test_id("workflow-template-empty")).to_be_visible()
        page.get_by_test_id("workflow-template-tab-all").click()
        page.get_by_test_id("workflow-template-search").fill("Instructions")  # a step title
        expect(cards).to_have_count(1)
        expect(cards.first).to_have_attribute("data-template-id", "pipe-image-edit")

        # One click loads the adapted graph and closes the picker.
        cards.first.click()
        expect(picker).to_be_hidden()
        gen_node = page.locator('.react-flow__node[data-id="gen1"] .wf-node')
        expect(gen_node).to_be_visible()
        expect(run_button).to_be_enabled()
        expect(page.locator(".react-flow__edge")).to_have_count(2)
        expect(page.get_by_test_id("workflow-empty-state")).to_have_count(0)
        page.get_by_test_id("workflow-save").click()
        saved = page.locator(".wf-library-item[data-workflow-slug]").first
        expect(saved).to_be_visible(timeout=15000)
        slug = saved.get_attribute("data-workflow-slug")
        graph = httpx.get(f"{base_url}/cockpit/api/graph/workflows/{slug}", timeout=10).json()["graph"]
        gen = next(n for n in graph["nodes"] if n["id"] == "gen1")
        assert gen["type"] == "edit_image" and gen["params"]["model_type"] == MODEL_QWEN
        assert all("_role" not in n["params"] and "_media" not in n["params"] for n in graph["nodes"])

        # With nodes on the canvas the toolbar opens the same picker and warns that it replaces them.
        page.get_by_test_id("workflow-templates-btn").click()
        expect(picker).to_be_visible()
        expect(picker.get_by_test_id("workflow-template-replaces")).to_be_visible()
        picker.get_by_role("button", name="Cancel").click()
        expect(picker).to_be_hidden()
        expect(page.get_by_test_id("workflow-templates-btn")).to_be_focused()
        expect(gen_node).to_be_visible()

        # The sidebar keeps the quick list, dimmed for templates this installation cannot run.
        page.get_by_test_id("workflow-sidebar-templates").click()
        expect(picker).to_be_visible()
        picker.locator("button[aria-label='Close templates']").click()
        expect(picker).to_be_hidden()
        not_ready = page.locator('[data-template-id="pipe-audio-music"].wf-template-btn')
        expect(not_ready).to_have_attribute("title", "No installed audio generation model (ACE-Step)")
        page.locator('[data-template-id="t2i-text-config"].wf-template-btn').click()
        expect(page.locator('.react-flow__node[data-id="prompt1"] .wf-node')).to_be_visible()
        open_workflow_more(page)
        expect(page.get_by_test_id("workflow-validate")).to_be_enabled()

        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()
