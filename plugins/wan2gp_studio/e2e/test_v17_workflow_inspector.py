"""Studio 1.7 Workflow inspector - shared renderer coverage (ST17-05).

The canvas runs in a sandboxed srcdoc iframe. Since 1.7 it receives the same
parameter modules the Generate view uses, so a native parameter is rendered,
validated and reset identically in both places. These tests drive real node
selection inside that iframe.
"""
import json

import pytest

CATALOG = {
    "nodes": [
        {"type": "generate_video", "label": "Generate video", "category": "generation", "description": "",
         "ports": {"inputs": [{"id": "prompt", "type": "TEXT", "label": "Prompt"}],
                   "outputs": [{"id": "video", "type": "VIDEO", "label": "Video"}]}},
    ],
    "models": [{
        "model_type": "stub-t2v",
        "name": "Stub T2V",
        "base_model_type": "stub-t2v",
        "base_name": "Stub family",
        "lora_family": "stub-t2v",
        "lora_family_name": "Stub family",
        "metadata": {"inputs": ["text"], "outputs": ["video"], "fps": 16,
                     "frames_minimum": 1, "frames_maximum": 81, "frames_steps": 4},
        "capabilities": {"outputs": ["video"], "inputs": ["text"], "main_output": ["VIDEO"],
                         "lora": True, "media_inputs": {}},
        "lora_supported": False,
        "loras": [],
        "resolution_choices": [{"label": "832x480", "value": "832x480", "tier": "480p"},
                               {"label": "1280x720", "value": "1280x720", "tier": "720p"}],
        "resolution_tiers": [{"label": "480p", "value": "480p"}],
        "native_settings": [
            {"key": "guidance_scale", "label": "Guidance scale", "type": "number",
             "min": 0, "max": 20, "step": 0.5},
            {"key": "sliding_window_size", "label": "Sliding window", "type": "integer",
             "min": 17, "max": 1024, "step": 8},
        ],
        "defaults": {"num_inference_steps": 30, "guidance_scale": 5, "sample_solver": ""},
        "attention_supported": True,
    }],
    "base_models": [],
    "processes": [],
    "ai_models": [],
    "aspect_ratios": [],
    "resolution_tiers": [],
    "blocks": [],
}

GRAPH = {"name": "inspector-probe", "nodes": [
    {"id": "n1", "type": "generate_video", "title": "Generate", "position": {"x": 80, "y": 80},
     "params": {"model_type": "stub-t2v", "prompt": "hello", "settings": {"sliding_window_size": 56}}}
], "edges": [], "groups": [], "settings": {}}


def _frame(page):
    for frame in page.frames:
        if frame.name == "workflow-frame":
            return frame
    raise AssertionError("canvas frame not found")


def _open_canvas(page):
    page.route("**/api/workflow/catalog*", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps(CATALOG)))
    page.route("**/api/workflow/workflows", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps([])))
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_selector("#workflow-canvas-host", timeout=15000)
    canvas = page.frame_locator("#workflow-frame")
    canvas.locator("#nodeSearch").wait_for(state="visible", timeout=20000)
    page.evaluate("(graph) => window.WanGPStudioCanvas.loadGraphIntoCanvas(graph)", GRAPH)
    canvas.locator(".node").first.click()
    canvas.locator("#inspector .ctl-field").first.wait_for(state="visible", timeout=15000)
    return canvas


def _settings(page):
    graph = page.evaluate("() => window.WanGPStudioCanvas.getGraph()")
    node = next(item for item in graph["nodes"] if item["id"] == "n1")
    return node["params"].get("settings") or {}


def _set_number(page, key, value):
    frame = _frame(page)
    return frame.evaluate(
        """([selector, next]) => {
             const element = document.querySelector(selector);
             if (!element) return false;
             element.value = next;
             element.dispatchEvent(new Event('change', { bubbles: true }));
             return true;
           }""",
        [f'#inspector [data-field="{key}"] input[type="number"]', str(value)],
    )


def test_canvas_frame_receives_the_shared_modules(page):
    _open_canvas(page)
    frame = _frame(page)
    modules = frame.evaluate(
        "() => ({schema: typeof window.WanGPStudioParameters,"
        " controls: typeof window.WanGPStudioControls, state: typeof window.WanGPStudioParameterState})")
    assert modules["schema"] == "object", modules
    assert modules["controls"] == "object", modules
    assert modules["state"] == "object", modules


def test_native_block_uses_shared_controls_and_ids(page):
    _open_canvas(page)
    frame = _frame(page)
    ids = frame.evaluate(
        "() => [...document.querySelectorAll('#inspector .native-settings [data-key]')].map(e => e.id)")
    assert ids, "no shared controls rendered"
    assert all(identifier.startswith("editNative_") for identifier in ids if identifier), ids
    # the node's own fields are not duplicated inside the native block
    duplicated = frame.evaluate(
        """() => ['num_inference_steps','video_length','seed']
              .filter(key => document.querySelector(`#inspector .native-settings [data-field="${key}"]`))""")
    assert duplicated == [], duplicated
    # ranges declared by the model reach the control
    limit = frame.evaluate(
        """() => { const input = document.querySelector('#inspector [data-field="guidance_scale"] input[type="range"]');
             return input ? [input.min, input.max, input.step] : null; }""")
    assert limit == ["0", "20", "0.5"], limit


def test_editing_a_native_control_updates_the_node(page):
    _open_canvas(page)
    assert _set_number(page, "guidance_scale", 7.5) is True
    page.wait_for_function(
        "() => window.WanGPStudioCanvas.getGraph().then(g => (g.nodes[0].params.settings||{}).guidance_scale === 7.5)",
        timeout=10000)
    assert _settings(page)["guidance_scale"] == 7.5


def test_modified_state_and_reset_clear_the_override(page):
    canvas = _open_canvas(page)
    field = '#inspector [data-field="sliding_window_size"]'
    # the node carried sliding_window_size=56, so the field is marked
    canvas.locator(f'{field}[data-modified="1"]').wait_for(state="visible", timeout=10000)
    assert canvas.locator(f'{field} [data-status]').is_visible()
    canvas.locator(f'{field} [data-action="reset-field"]').click()
    page.wait_for_function(
        """() => window.WanGPStudioCanvas.getGraph()
             .then(g => !Object.prototype.hasOwnProperty.call(g.nodes[0].params.settings || {}, 'sliding_window_size'))""",
        timeout=10000)
    assert "sliding_window_size" not in _settings(page)


def test_invalid_native_value_is_not_written(page):
    _open_canvas(page)
    before = _settings(page)
    # 2048 is above the 1024 maximum the model declares
    assert _set_number(page, "sliding_window_size", 2048) is True
    page.wait_for_timeout(400)
    after = _settings(page)
    assert after.get("sliding_window_size") == before.get("sliding_window_size"), after


EDGE_GRAPH = {"name": "inherited", "nodes": [
    {"id": "n1", "type": "generate_video", "title": "Source", "position": {"x": 40, "y": 40},
     "params": {"model_type": "stub-t2v", "prompt": "a", "settings": {}}},
    {"id": "n2", "type": "generate_video", "title": "Target", "position": {"x": 380, "y": 40},
     "params": {"model_type": "stub-t2v", "prompt": "b", "settings": {}}},
], "edges": [
    {"id": "e1", "source": {"node": "n1", "port": "output"}, "target": {"node": "n2", "port": "prompt"}, "type": "TEXT"},
], "groups": [], "settings": {}}


def test_connected_input_is_marked_as_inherited(page):
    """ST17-03: a value that comes from a connected node is labelled, not shown as
    an ordinary local value."""
    page.route("**/api/workflow/catalog*", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps(CATALOG)))
    page.route("**/api/workflow/workflows", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps([])))
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_selector("#workflow-canvas-host", timeout=15000)
    canvas = page.frame_locator("#workflow-frame")
    canvas.locator("#nodeSearch").wait_for(state="visible", timeout=20000)
    page.evaluate("(graph) => window.WanGPStudioCanvas.loadGraphIntoCanvas(graph)", EDGE_GRAPH)
    canvas.locator('[data-node-id="n2"]').wait_for(state="visible", timeout=15000)
    canvas.locator('[data-node-id="n2"]').click()
    canvas.locator(".connected-hint").first.wait_for(state="visible", timeout=15000)
    hint = canvas.locator("#inspector .connected-hint").first
    assert "From node" in hint.inner_text()
    assert hint.locator(".ctl-status-inherited").count() == 1
    # the inherited value is visible but not editable in the node
    assert canvas.locator("#editPrompt").is_disabled()
