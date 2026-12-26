"""Browser E2E for WF-004 reusable macro (subgraph) nodes: collapse, interface ports, recipe, expand."""
import json
import os
import sys

import httpx
from playwright.sync_api import expect

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TESTS_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_spa_workflow import MODEL_QWEN, graph_browser, graph_server_url, open_workflow_more  # noqa: E402, F401 - pytest fixtures


def _fixture_ir():
    return {
        "schema": "wan2gp-studio-graph",
        "version": 1,
        "name": "Subgraph fixture",
        "nodes": [
            {"id": "t", "type": "text", "title": "Text", "enabled": True, "position": {"x": 40, "y": 80}, "params": {"text": "a cat"}},
            {"id": "enh", "type": "prompt_enhancer", "title": "Enhancer", "enabled": True, "position": {"x": 280, "y": 80}, "params": {}},
            {"id": "gen", "type": "generate_image", "title": "Gen A", "enabled": True, "position": {"x": 520, "y": 80}, "params": {"model_type": MODEL_QWEN, "prompt": "x", "seed": 4}},
            {"id": "gen2", "type": "generate_image", "title": "Gen B", "enabled": True, "position": {"x": 780, "y": 80}, "params": {"model_type": MODEL_QWEN, "prompt": "y", "seed": 5}},
        ],
        "edges": [
            {"id": "e1", "source": {"node": "t", "port": "text"}, "target": {"node": "enh", "port": "prompt"}},
            {"id": "e2", "source": {"node": "enh", "port": "text"}, "target": {"node": "gen", "port": "prompt"}},
            {"id": "e3", "source": {"node": "gen", "port": "output"}, "target": {"node": "gen2", "port": "image_start"}},
        ],
    }


def _import_fixture(page, base_url, tmp_path):
    path = tmp_path / "macro_fixture.studio.json"
    path.write_text(json.dumps(_fixture_ir()), encoding="utf-8")
    page.goto(f"{base_url}/cockpit/#/workflow")
    expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)
    page.get_by_test_id("workflow-import-input").set_input_files(str(path))
    expect(page.locator('.react-flow__node[data-id="enh"] .wf-node')).to_be_visible(timeout=15000)
    expect(page.locator(".react-flow__node")).to_have_count(4)
    expect(page.locator(".react-flow__edge")).to_have_count(3)  # initial handles measured & edges rendered


def test_collapse_macro_validate_recipe_and_expand(graph_server_url, graph_browser, tmp_path):  # noqa: F811 - pytest fixtures
    base_url, _server_root, _session = graph_server_url
    context = graph_browser.new_context(viewport={"width": 1780, "height": 1100})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        _import_fixture(page, base_url, tmp_path)

        # Multi-select enh + gen (Control-click) and collapse into one macro node.
        page.locator('.react-flow__node[data-id="enh"]').click()
        page.locator('.react-flow__node[data-id="gen"]').click(modifiers=["Control"])
        open_workflow_more(page)
        page.get_by_test_id("workflow-collapse-macro").click()

        macro_card = page.locator('.wf-node[data-node-type="subgraph"]')
        expect(macro_card).to_be_visible()
        expect(page.locator(".react-flow__node")).to_have_count(3)
        expect(macro_card).to_contain_text("Macro · 2 inner nodes")
        macro_rows = macro_card.locator(".wf-port-label").all_inner_texts()
        assert any("prompt" in label for label in macro_rows)
        assert any("output" in label for label in macro_rows)
        expect(page.locator(".react-flow__edge")).to_have_count(2)

        # Inspector shows macro interface and inner nodes; Validate passes on server.
        macro_node_id = page.locator('.react-flow__node:has(.wf-node[data-node-type="subgraph"])').get_attribute("data-id")
        expect(page.get_by_test_id("graph-inspector")).to_have_attribute("data-node-type", "subgraph")
        expect(page.get_by_test_id("macro-interface")).to_contain_text("prompt")
        expect(page.get_by_test_id("macro-inner-nodes")).to_contain_text("prompt_enhancer")
        open_workflow_more(page)
        page.get_by_test_id("workflow-validate").click()
        report = page.get_by_test_id("workflow-validation-report")
        expect(report).to_be_visible(timeout=15000)
        expect(report).to_have_attribute("data-ok", "true")

        # Save workflow: macro stays intact in Studio IR.
        page.locator('input[aria-label="Workflow name"]').fill("Macro saved workflow")
        page.get_by_test_id("workflow-save").click()
        expect(page.locator(".wf-library-item[data-workflow-slug]")).to_have_count(1, timeout=15000)
        listed = httpx.get(f"{base_url}/cockpit/api/graph/workflows", timeout=10).json()
        slug = next(w["slug"] for w in listed if w["name"] == "Macro saved workflow")
        saved_graph = httpx.get(f"{base_url}/cockpit/api/graph/workflows/{slug}", timeout=10).json()["graph"]
        saved_macro = next(n for n in saved_graph["nodes"] if n["id"] == macro_node_id)
        assert saved_macro["type"] == "subgraph" and len(saved_macro["params"]["subgraph"]["graph"]["nodes"]) == 2

        # Save as recipe -> library entry marked kind=macro, then expand back to inner nodes.
        page.get_by_test_id("macro-save-recipe-btn").click()
        expect(page.locator('.wf-library-item button[data-macro="true"]')).to_have_count(1, timeout=15000)
        page.get_by_test_id("macro-expand-btn").click()
        expect(page.locator(".react-flow__node")).to_have_count(4)
        expect(page.locator('.wf-node[data-node-type="subgraph"]')).to_have_count(0)
        expect(page.locator('.react-flow__node[data-id="enh"] .wf-node')).to_be_visible()

        open_workflow_more(page)
        page.get_by_test_id("workflow-validate").click()
        expect(page.get_by_test_id("workflow-validation-report")).to_have_attribute("data-ok", "true", timeout=15000)
        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()


def test_insert_macro_recipe_from_sidebar_and_explode_via_menu(graph_server_url, graph_browser):  # noqa: F811 - pytest fixtures
    base_url, _server_root, _session = graph_server_url
    inner = _fixture_ir()["nodes"][:2]
    inner_graph = {
        "schema": "wan2gp-studio-graph", "version": 1, "name": "Recipe chain",
        "nodes": inner,
        "edges": [{"id": "re1", "source": {"node": "t", "port": "text"}, "target": {"node": "enh", "port": "prompt"}}],
    }
    collapsed = httpx.post(
        f"{base_url}/cockpit/api/graph/subgraphs/collapse",
        json={"graph": inner_graph, "selected_ids": ["t", "enh"], "name": "Recipe prompt enhancer"},
        timeout=10,
    ).json()["node"]
    sub = collapsed["params"]["subgraph"]
    saved = httpx.post(
        f"{base_url}/cockpit/api/graph/blocks",
        json={"graph": sub["graph"], "interface": sub["interface"], "name": "Recipe prompt enhancer"},
        timeout=10,
    )
    assert saved.status_code == 200 and saved.json()["kind"] == "macro"

    context = graph_browser.new_context(viewport={"width": 1780, "height": 1100})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        page.goto(f"{base_url}/cockpit/#/workflow")
        expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)
        btn = page.locator('button[data-macro="true"]', has_text="Recipe prompt enhancer")
        expect(btn).to_be_visible(timeout=15000)
        btn.click()

        macro_card = page.locator('.wf-node[data-node-type="subgraph"]')
        expect(macro_card).to_be_visible()
        expect(page.locator(".react-flow__node")).to_have_count(1)
        expect(macro_card.locator(".wf-port-label")).to_have_count(0)  # self-contained chain, no outer boundary ports

        # Right-click menu offers ungroup for macro nodes.
        page.locator('.react-flow__node .wf-node[data-node-type="subgraph"]').click(button="right")
        menu_btn = page.get_by_test_id("node-menu-explode-macro")
        expect(menu_btn).to_be_visible()
        menu_btn.click()
        expect(page.locator(".react-flow__node")).to_have_count(2)
        expect(page.locator('.wf-node[data-node-type="subgraph"]')).to_have_count(0)
        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()
