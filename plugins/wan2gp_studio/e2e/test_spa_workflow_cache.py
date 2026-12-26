"""Browser E2E for step memoization: the "Reuse cached outputs" toggle with its badges, run-up-to-node and retry.

The E2E server of ``test_spa_workflow`` counts the generation and post-processing jobs it receives, so the
test can tell which nodes ran and which took their output from an earlier run.
"""
import httpx
from playwright.sync_api import expect

from test_spa_workflow import MODEL_QWEN, graph_browser, graph_server_url, open_workflow_more  # noqa: E402, F401 - pytest fixtures

SETTLED = "([previous, status]) => { const el = document.querySelector('[data-testid=\"graph-run-status\"]'); return Boolean(el) && el.getAttribute('data-run-id') !== previous && el.getAttribute('data-status') === status; }"


def test_reuse_cached_outputs_run_up_to_and_retry(graph_server_url, graph_browser):  # noqa: F811 - pytest fixtures
    base_url, _server_root, session = graph_server_url
    session.submitted.clear()
    session.media_calls.clear()
    seeded_graph = {
        "schema": "wan2gp-studio-graph",
        "version": 1,
        "name": "Step Cache E2E",
        "nodes": [
            {"id": "prompt1", "type": "text", "title": "Prompt", "enabled": True, "position": {"x": 40, "y": 140}, "params": {"text": "cache e2e"}},
            {"id": "gen1", "type": "generate_image", "title": "First Image", "enabled": True, "position": {"x": 300, "y": 140},
             "params": {"model_type": MODEL_QWEN, "seed": 7}},
            {"id": "gen2", "type": "generate_image", "title": "Second Image", "enabled": True, "position": {"x": 560, "y": 140},
             "params": {"model_type": MODEL_QWEN, "seed": 7, "prompt": "second stage"}},
            {"id": "up1", "type": "postprocess", "title": "Spatial Upscale", "enabled": True, "position": {"x": 820, "y": 140},
             "params": {"process_type": "spatial_upsampling", "method": "lanczos", "parameters": {"multiplier": 2}}},
        ],
        "edges": [
            {"id": "e1", "source": {"node": "prompt1", "port": "text"}, "target": {"node": "gen1", "port": "prompt"}},
            {"id": "e2", "source": {"node": "gen1", "port": "output"}, "target": {"node": "gen2", "port": "image_start"}},
            {"id": "e3", "source": {"node": "gen2", "port": "output"}, "target": {"node": "up1", "port": "media"}},
        ],
    }
    saved = httpx.post(f"{base_url}/cockpit/api/graph/workflows", json={"graph": seeded_graph, "name": "Step Cache E2E"}, timeout=10)
    assert saved.status_code == 200, saved.text

    context = graph_browser.new_context(viewport={"width": 1720, "height": 1080})
    page = context.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    try:
        page.goto(f"{base_url}/cockpit/#/workflow")
        expect(page.get_by_test_id("workflow-view")).to_be_visible(timeout=20000)
        page.locator('.wf-library-item[data-workflow-slug="step-cache-e2e"] button').first.click()

        def node(node_id: str):
            return page.locator(f'.react-flow__node[data-id="{node_id}"] .wf-node')

        run_status = page.get_by_test_id("graph-run-status")
        open_workflow_more(page)
        reuse_toggle = page.get_by_test_id("workflow-reuse-cached")
        expect(reuse_toggle).not_to_be_checked()
        page.get_by_test_id("workflow-more").locator("summary").click()

        def wait_for_run(previous: str, status: str = "completed"):
            page.wait_for_function(SETTLED, arg=[previous, status], timeout=45000)

        def run_to(status: str = "completed"):
            previous = run_status.get_attribute("data-run-id") or ""
            page.get_by_test_id("workflow-run").click()
            wait_for_run(previous, status)

        # 1. A plain run executes everything; reuse is opt-in and there is nothing to retry yet.
        run_to()
        expect(node("gen2")).to_have_attribute("data-node-status", "done")
        assert (len(session.submitted), len(session.media_calls)) == (2, 1), (session.submitted, session.media_calls)
        expect(page.get_by_test_id("workflow-retry-failed")).to_be_disabled()

        # 2. With reuse on, the server reports which nodes a run would take from their earlier run.
        open_workflow_more(page)
        reuse_toggle.check()
        page.get_by_test_id("workflow-more").locator("summary").click()
        for node_id in ("prompt1", "gen1", "gen2", "up1"):
            expect(node(node_id)).to_have_attribute("data-node-cached", "true", timeout=15000)
        expect(node("gen1").locator(".wf-badge-cached")).to_have_text("cached")

        # 3. Nothing changed: nothing runs, every node reports "reused".
        run_to()
        for node_id in ("prompt1", "gen1", "gen2", "up1"):
            expect(node(node_id)).to_have_attribute("data-node-status", "reused")
        expect(node("gen1").locator(".wf-badge-cached")).to_have_count(0, timeout=15000)
        assert (len(session.submitted), len(session.media_calls)) == (2, 1)

        # 4. Editing the upscale parameter: only the upscale runs again. (A node showing "reused" is known
        #    to be reusable, so it carries no second badge.)
        node("up1").locator(".wf-node-header").click()
        page.get_by_test_id("postprocess-param-multiplier").select_option("4")
        expect(node("up1")).to_have_attribute("data-node-cached", "false", timeout=15000)
        expect(node("up1").locator(".wf-badge-cached")).to_have_count(0, timeout=15000)  # after the server re-checked
        expect(node("gen1")).to_have_attribute("data-node-status", "reused")
        run_to()
        expect(node("gen1")).to_have_attribute("data-node-status", "reused")
        expect(node("gen2")).to_have_attribute("data-node-status", "reused")
        expect(node("up1")).to_have_attribute("data-node-status", "done")
        expect(node("up1")).to_have_attribute("data-node-cached", "true", timeout=15000)
        assert (len(session.submitted), len(session.media_calls)) == (2, 2)

        # 5. A failure in the second generation stops the run; retry continues from it and keeps the first image.
        node("gen2").locator(".wf-node-header").click()
        page.get_by_test_id("inspector-prompt-textarea").fill("failgraph stage")
        run_to("failed")
        expect(node("gen1")).to_have_attribute("data-node-status", "reused")
        expect(node("gen2")).to_have_attribute("data-node-status", "error")
        open_workflow_more(page)
        retry = page.get_by_test_id("workflow-retry-failed")
        expect(retry).to_be_enabled()
        page.get_by_test_id("inspector-prompt-textarea").fill("second stage fixed")
        previous = run_status.get_attribute("data-run-id") or ""
        retry.click()
        wait_for_run(previous)
        expect(node("gen1")).to_have_attribute("data-node-status", "reused")
        expect(node("gen2")).to_have_attribute("data-node-status", "done")
        expect(node("up1")).to_have_attribute("data-node-status", "done")
        # Two generations in step 1, then the failed one and the retried one; the first image never ran again.
        assert (len(session.submitted), len(session.media_calls)) == (4, 3)
        expect(retry).to_be_disabled(timeout=15000)

        # 6. "Run up to this node" (the node's context menu) leaves the nodes after it as they are.
        page.locator('.react-flow__node[data-id="gen2"] .wf-node-header').click(button="right")
        menu = page.get_by_test_id("workflow-node-menu")
        expect(menu).to_be_visible()
        expect(menu).to_have_attribute("data-node-id", "gen2")
        previous = run_status.get_attribute("data-run-id") or ""
        menu.get_by_test_id("node-menu-run-up-to").click()
        wait_for_run(previous)
        expect(node("gen2")).to_have_attribute("data-node-status", "reused")
        expect(node("up1")).to_have_attribute("data-node-status", "excluded")
        expect(node("up1")).to_contain_text("Not run")
        assert (len(session.submitted), len(session.media_calls)) == (4, 3)
        expect(menu).to_have_count(0)

        # The same action sits in the inspector of the selected node.
        expect(page.get_by_test_id("inspector-run-up-to")).to_be_visible()

        assert page_errors == [], f"Page errors: {page_errors}"
    finally:
        context.close()
