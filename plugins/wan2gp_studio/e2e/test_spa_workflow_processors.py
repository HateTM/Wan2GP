"""Browser E2E for the postprocess node: stage, processors, parameters and validation driven by the processor catalog.

The E2E server runs without a WanGP host, so the catalog of ``test_spa_workflow.graph_server_url`` is the
sample shared with the Python and Vitest suites; the session records the media post-processing calls.
"""
import json
import os
import sys

import httpx
from playwright.sync_api import expect

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

from test_spa_workflow import MODEL_QWEN, graph_browser, graph_server_url, open_workflow_more  # noqa: E402, F401 - pytest fixtures


def _stored_nodes(base_url: str, slug: str) -> list[dict]:
    return httpx.get(f"{base_url}/cockpit/api/graph/workflows/{slug}", timeout=10).json()["graph"]["nodes"]


def test_postprocess_node_reads_processors_from_the_catalog(graph_server_url, graph_browser):  # noqa: F811 - pytest fixtures
    base_url, _server_root, session = graph_server_url
    seeded_graph = {
        "schema": "wan2gp-studio-graph",
        "version": 1,
        "name": "Processor Catalog E2E",
        "nodes": [
            {"id": "gen1", "type": "generate_image", "title": "Generate Image", "enabled": True, "position": {"x": 60, "y": 140},
             "params": {"model_type": MODEL_QWEN, "prompt": "catalog e2e"}},
            # Saved by an earlier release: the scale is glued into the method.
            {"id": "up1", "type": "postprocess", "title": "Spatial Upscale", "enabled": True, "position": {"x": 460, "y": 140},
             "params": {"process_type": "spatial_upsampling", "method": "lanczos2"}},
        ],
        "edges": [{"id": "e1", "source": {"node": "gen1", "port": "output"}, "target": {"node": "up1", "port": "media"}}],
    }
    saved = httpx.post(f"{base_url}/cockpit/api/graph/workflows", json={"graph": seeded_graph, "name": "Processor Catalog E2E"}, timeout=10)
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
        up_node = page.locator('.react-flow__node[data-id="up1"]')
        expect(up_node).to_be_visible(timeout=15000)
        up_node.locator(".wf-node-header").click()
        expect(page.get_by_test_id("graph-inspector")).to_have_attribute("data-node-type", "postprocess", timeout=10000)

        # The stages and processors are the catalog's; an image feeds the node, so video-only and disabled
        # processors stay visible but cannot be picked.
        stage_select = page.get_by_test_id("postprocess-type-select")
        processor_select = page.get_by_test_id("postprocess-processor-select")
        assert stage_select.locator("option").all_inner_texts() == [
            "Spatial Upsampling", "Temporal Upsampling", "Soundtrack", "Voice Replacement", "Audio Edit",
        ]
        choices = {option.get_attribute("value"): option.inner_text() for option in processor_select.locator("option").all()}
        assert set(choices) == {"lanczos", "seedvr2", "ltx25_refine", "h3facerefine", "flashvsr"}
        assert "RIFE v4.26" not in choices.values()  # a temporal processor is not offered for spatial upsampling
        assert processor_select.locator('option[value="ltx25_refine"]').is_disabled()
        flashvsr = processor_select.locator('option[value="flashvsr"]')
        assert flashvsr.is_disabled() and flashvsr.inner_text().endswith("— unavailable")

        # The legacy value decodes into the processor and its scale; a wired media input hides the source field.
        expect(processor_select).to_have_value("lanczos")
        scale = page.get_by_test_id("postprocess-param-multiplier")
        expect(scale).to_have_value("2")
        expect(page.get_by_test_id("postprocess-source-path")).to_have_count(0)
        expect(page.get_by_test_id("postprocess-weights")).to_have_count(0)  # Lanczos needs no weights

        # Choosing a processor writes its defaults and shows the parameters it declares.
        processor_select.select_option("seedvr2")
        expect(page.get_by_test_id("postprocess-weights")).to_have_attribute("data-state", "missing")
        prompt = page.get_by_test_id("postprocess-param-prompt")
        expect(prompt).to_be_visible()
        expect(scale).to_have_value("2")
        scale.select_option("4")
        prompt.fill("a fox in the rain")

        # Each stage offers its own processors with their defaults.
        stage_select.select_option("temporal_upsampling")
        expect(processor_select).to_have_value("rife")
        expect(prompt).to_have_count(0)
        assert [option.get_attribute("value") for option in processor_select.locator("option").all()] == ["rife"]
        stage_select.select_option("soundtrack")
        expect(processor_select).to_have_value("mmaudio")
        expect(page.get_by_test_id("postprocess-param-seed")).to_have_value("-1")
        stage_select.select_option("spatial_upsampling")
        expect(processor_select).to_have_value("lanczos")
        processor_select.select_option("seedvr2")
        scale.select_option("4")
        prompt.fill("a fox in the rain")

        open_workflow_more(page)
        page.get_by_test_id("workflow-validate").click()
        report = page.get_by_test_id("workflow-validation-report")
        expect(report).to_have_attribute("data-ok", "true", timeout=15000)

        # Saved params are the canonical processor id with its parameters.
        page.get_by_test_id("workflow-save").click()
        expect(page.get_by_test_id("workflow-save")).to_be_disabled(timeout=15000)
        stored = {node["id"]: node["params"] for node in _stored_nodes(base_url, slug)}
        assert stored["up1"] == {"process_type": "spatial_upsampling", "method": "seedvr2", "parameters": {"multiplier": 4, "prompt": "a fox in the rain"}}

        # A postprocess node added from the palette starts from the first selectable processor; with nothing
        # wired into it, the file to process is typed.
        page.locator('button[data-node-type="postprocess"]').click()
        added = page.locator(".react-flow__node", has_text="Postprocess").last
        expect(added).to_be_visible()
        added.locator(".wf-node-header").click()
        expect(page.get_by_test_id("postprocess-processor-select")).to_have_value("lanczos")
        page.get_by_test_id("postprocess-source-path").fill("C:/clips/typed.mp4")
        page.get_by_test_id("workflow-save").click()
        expect(page.get_by_test_id("workflow-save")).to_be_disabled(timeout=15000)
        added_params = next(node["params"] for node in _stored_nodes(base_url, slug) if node["id"].startswith("node_"))
        assert added_params == {
            "process_type": "spatial_upsampling", "method": "lanczos", "parameters": {"multiplier": 2}, "media_source": "C:/clips/typed.mp4",
        }
        page.get_by_test_id("inspector-delete-node").click()
        page.get_by_role("dialog").get_by_role("button", name="Delete node").click()
        expect(added).to_have_count(0)

        # The run hands WanGP the serialized processor value with its parameters in the slot dictionary.
        session.media_calls.clear()
        page.get_by_test_id("workflow-run").click()
        expect(page.get_by_test_id("graph-run-status")).to_have_attribute("data-status", "completed", timeout=45000)
        assert len(session.media_calls) == 1, session.media_calls
        call = session.media_calls[0]
        assert call["spatial_upsampling"] == "seedvr2*4"
        assert call["spatial_postprocessing_parameters"] == {"prompt": "a fox in the rain"}
        assert call["media_source"].endswith(".png") and call["return_media"] is True

        # An unknown processor is reported by the server-side catalog check.
        up_node.locator(".wf-node-header").click()
        page.get_by_test_id("inspector-json-editor").fill(json.dumps({"process_type": "spatial_upsampling", "method": "nope", "parameters": {}}))
        page.get_by_role("button", name="Apply JSON").click()
        open_workflow_more(page)
        page.get_by_test_id("workflow-validate").click()
        expect(report).to_have_attribute("data-ok", "false", timeout=15000)
        expect(report).to_contain_text("unknown spatial_upsampling processor 'nope'")

        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()
