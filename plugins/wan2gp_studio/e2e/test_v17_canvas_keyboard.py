"""Studio 1.7 canvas keyboard accessibility (ST17-09).

Nodes and ports are focusable with an accessible name, arrows move the
selection, Delete removes it and hands focus to a neighbour, and a connection
can be made without the mouse. The canvas lives in a sandboxed iframe, so every
assertion runs against that frame.
"""
import json

from test_v17_workflow_inspector import CATALOG, _frame

GRAPH = {"name": "keyboard", "nodes": [
    {"id": "n1", "type": "generate_video", "title": "Generate", "position": {"x": 40, "y": 40},
     "params": {"model_type": "stub-t2v", "prompt": "hello", "settings": {}}},
    {"id": "n2", "type": "edit_video", "title": "Edit", "position": {"x": 360, "y": 40},
     "params": {"model_type": "stub-t2v", "prompt": "", "settings": {}}},
], "edges": [], "groups": [], "settings": {}}


def _open(page, graph=None):
    page.route("**/api/workflow/catalog*", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps(CATALOG)))
    page.route("**/api/workflow/workflows", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps([])))
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_selector("#workflow-canvas-host", timeout=15000)
    canvas = page.frame_locator("#workflow-frame")
    canvas.locator("#nodeSearch").wait_for(state="visible", timeout=20000)
    page.evaluate("(graph) => window.WanGPStudioCanvas.loadGraphIntoCanvas(graph)", graph or GRAPH)
    canvas.locator('[data-node-id="n1"]').wait_for(state="visible", timeout=15000)
    return canvas


def _graph(page):
    return page.evaluate("() => window.WanGPStudioCanvas.getGraph()")


def _node(page, node_id):
    return next(item for item in _graph(page)["nodes"] if item["id"] == node_id)


def _focused_node(page):
    return _frame(page).evaluate("() => document.activeElement?.dataset?.nodeId || null")


def test_nodes_are_focusable_with_an_accessible_name(page):
    canvas = _open(page)
    node = canvas.locator('[data-node-id="n1"]')
    assert node.get_attribute("tabindex") == "0"
    assert node.get_attribute("role") == "group"
    label = node.get_attribute("aria-label")
    assert "Generate" in label and "Stub T2V" in label, label
    # ports are reachable too, each with its own name
    port = canvas.locator('[data-node-id="n1"] .port.out').first
    assert port.get_attribute("aria-label")
    assert "Output port" in port.get_attribute("aria-label")


def test_arrow_keys_move_the_selected_node(page):
    canvas = _open(page)
    node = canvas.locator('[data-node-id="n1"]')
    node.focus()
    node.press("ArrowRight")
    node.press("ArrowRight")
    node.press("ArrowDown")
    page.wait_for_timeout(200)
    moved = _node(page, "n1")
    assert moved["position"]["x"] == 60, moved["position"]
    assert moved["position"]["y"] == 50, moved["position"]
    # Shift = precise 1px step
    node.press("Shift+ArrowLeft")
    page.wait_for_timeout(200)
    assert _node(page, "n1")["position"]["x"] == 59


def test_enter_selects_and_escape_clears(page):
    canvas = _open(page)
    node = canvas.locator('[data-node-id="n1"]')
    node.focus()
    node.press("Enter")
    canvas.locator("#inspector .ctl-field, #inspector #editTitle").first.wait_for(state="visible", timeout=10000)
    assert canvas.locator('[data-node-id="n1"][aria-current="true"]').count() == 1
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    # nothing selected: the inspector falls back to the workflow settings panel
    assert canvas.locator('[data-node-id="n1"][aria-current="true"]').count() == 0
    assert "Workflow settings" in canvas.locator("#inspector h4").inner_text()


def test_delete_removes_the_node_and_focuses_a_neighbour(page):
    canvas = _open(page)
    node = canvas.locator('[data-node-id="n1"]')
    node.focus()
    node.press("Delete")
    page.wait_for_timeout(400)
    remaining = [item["id"] for item in _graph(page)["nodes"]]
    assert remaining == ["n2"], remaining
    assert _focused_node(page) == "n2"


def test_typing_in_the_inspector_does_not_delete_the_node(page):
    canvas = _open(page)
    canvas.locator('[data-node-id="n1"]').click()
    title = canvas.locator("#editTitle")
    title.wait_for(state="visible", timeout=10000)
    title.fill("")
    title.press("Backspace")
    title.press("Delete")
    page.wait_for_timeout(300)
    assert [item["id"] for item in _graph(page)["nodes"]] == ["n1", "n2"]


def test_keyboard_makes_a_connection(page):
    canvas = _open(page)
    source = canvas.locator('[data-node-id="n1"] .port.out[data-type="VIDEO"]').first
    source.focus()
    source.press("Enter")
    page.wait_for_timeout(200)
    assert "Connecting" in _frame(page).evaluate("() => document.getElementById('status').textContent")
    target = canvas.locator('[data-node-id="n2"] .port.in[data-type="VIDEO"]').first
    target.focus()
    target.press("Enter")
    page.wait_for_timeout(400)
    edges = _graph(page)["edges"]
    assert len(edges) == 1, edges
    assert edges[0]["source"]["node"] == "n1"
    assert edges[0]["target"]["node"] == "n2"
