"""Studio 1.7 Generate inspector - browser coverage (ST17-15).

The 1.6 suite proved that Generate could load a model and submit a task. These
tests cover what 1.7 adds: the visual parameter form is built from the model's
own metadata, field states and reset are scoped, the advanced JSON stays a
first-class editor in both directions, and switching models keeps compatible
values instead of silently resetting them.

The harness has no live WanGP runtime, so each test injects a model detail and
a catalog entry shaped exactly like `/api/models/<type>` and
`/api/workflow/catalog` (see docs/STUDIO_PARAMETER_SCHEMA.md).
"""
import json

import pytest

STUB_SCRIPT = """
(payload) => {
  const detail = payload.detail;
  const catalog = payload.catalog;
  const original = window.WanGPStudio.api;
  window.WanGPStudio.api = async (path, options) => {
    if (path.startsWith("api/models/") && path.includes("/settings")) {
      return { model_type: "stub-t2v", prompt: "", num_inference_steps: 12 };
    }
    if (path.startsWith("api/models/")) {
      const name = decodeURIComponent(path.split("/").pop());
      const model = detail[name];
      if (!model) throw new Error("unknown model " + name);
      return model;
    }
    if (path === "api/workflow/catalog") return catalog;
    if (path === "api/jobs") { window.__submitted = JSON.parse(options.body).settings; return { id: "job-1" }; }
    return original(path, options);
  };
  return true;
}
"""

VIDEO_DETAIL = {
    "stub-t2v": {
        "model": {"name": "Stub T2V", "model_type": "stub-t2v"},
        "metadata": {"inputs": ["text"], "outputs": ["video"], "fps": 16,
                     "frames_minimum": 1, "frames_maximum": 81, "frames_steps": 4},
        "defaults": {"model_type": "stub-t2v", "prompt": "", "negative_prompt": "",
                     "resolution": "832x480", "video_length": 81, "num_inference_steps": 30,
                     "guidance_scale": 5, "seed": -1, "batch_size": 1},
        "presets": {"settings": [{"id": "user_settings:demo.json", "type": "user settings"}]},
        "loras": {"supported": True, "loras": [], "count": 0},
    },
    "stub-i2v": {
        "model": {"name": "Stub I2V", "model_type": "stub-i2v"},
        "metadata": {"inputs": ["image", "text"], "outputs": ["video"], "fps": 16,
                     "frames_minimum": 1, "frames_maximum": 121, "frames_steps": 4},
        "defaults": {"model_type": "stub-i2v", "prompt": "", "resolution": "640x480",
                     "video_length": 121, "num_inference_steps": 20, "seed": -1,
                     "batch_size": 1, "image_guide": None},
        "presets": {"settings": []},
        "loras": {"supported": False, "loras": [], "count": 0},
    },
}

CATALOG = {
    "models": [{
        "model_type": "stub-t2v",
        "name": "Stub T2V",
        "base_name": "Stub family",
        "capabilities": {"outputs": ["video"], "inputs": ["text"], "lora": True},
        "native_settings": [
            {"key": "guidance_scale", "label": "Guidance scale", "type": "number", "min": 0, "max": 20, "step": 0.5},
            {"key": "flow_shift", "label": "Flow shift", "type": "number", "min": 1, "max": 12, "step": 0.1},
            {"key": "sliding_window_size", "label": "Sliding window", "type": "integer", "min": 17, "max": 1024, "step": 8},
        ],
        "resolution_choices": [{"label": "832x480", "value": "832x480"}, {"label": "1280x720", "value": "1280x720"}],
        "defaults": {},
    }],
}


def _open_generate(page, detail=None):
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate(STUB_SCRIPT, {"detail": detail or VIDEO_DETAIL, "catalog": CATALOG})
    page.evaluate("window.WanGPStudioGenerate.preset('stub-t2v')")
    page.wait_for_selector("#generate-inspector .ctl-field", timeout=15000)


def _field(page, key):
    return page.locator('[data-field="%s"]' % key)


def test_inspector_is_built_from_model_metadata(page):
    _open_generate(page)
    sections = page.eval_on_selector_all(
        "#generate-inspector .ctl-section", "nodes => nodes.map(n => n.dataset.group)"
    )
    assert sections == ["generation", "motion", "sampling"], sections
    # frames bounds come from metadata, not from the view
    frames = _field(page, "video_length").locator("input")
    assert frames.get_attribute("max") == "81"
    assert frames.get_attribute("step") == "4"
    # native settings keep the label and the range the model declares
    guidance = _field(page, "guidance_scale").locator("input.ctl-range")
    assert guidance.get_attribute("min") == "0"
    assert guidance.get_attribute("max") == "20"
    # resolution choices come from the catalog
    options = page.eval_on_selector_all(
        '[data-field="resolution"] option', "nodes => nodes.map(n => n.value)"
    )
    assert "1280x720" in options
    # nothing from another capability leaks in
    assert page.locator('[data-field="force_fps"]').count() == 0


def test_modified_badge_and_scoped_reset(page):
    _open_generate(page)
    steps = _field(page, "num_inference_steps").locator("input")
    assert steps.input_value() == "30"
    steps.fill("45")
    steps.press("Tab")
    page.wait_for_selector('[data-field="num_inference_steps"][data-modified="1"]', timeout=5000)
    assert _field(page, "num_inference_steps").locator("[data-status]").is_visible()
    # a second field stays untouched by the first reset
    seed = _field(page, "seed").locator("input")
    seed.fill("4242")
    seed.press("Tab")
    _field(page, "num_inference_steps").locator('[data-action="reset-field"]').click()
    page.wait_for_function(
        "() => document.querySelector('[data-field=\"num_inference_steps\"] input').value === '30'",
        timeout=5000,
    )
    assert seed.input_value() == "4242"
    # the advanced JSON reflects the control edits
    text = page.locator("#generate-settings-json").input_value()
    assert json.loads(text)["seed"] == 4242


def test_invalid_json_is_rejected_and_reported(page):
    _open_generate(page)
    editor = page.locator("#generate-settings-json")
    editor.fill('{"num_inference_steps": 12,')
    page.wait_for_selector("#generate-json-error:not([hidden])", timeout=5000)
    # the previous, valid state is still in the controls
    assert _field(page, "num_inference_steps").locator("input").input_value() == "30"


def test_advanced_json_drives_the_controls(page):
    _open_generate(page)
    editor = page.locator("#generate-settings-json")
    payload = json.loads(editor.input_value())
    payload["num_inference_steps"] = 12
    payload["plugin_private"] = {"kept": True}
    editor.fill(json.dumps(payload, indent=2))
    page.wait_for_function(
        "() => document.querySelector('[data-field=\"num_inference_steps\"] input').value === '12'",
        timeout=5000,
    )
    # an unknown key survives a reset-all and is reported, not deleted
    page.locator("#generate-reset-all").click()
    page.wait_for_function(
        "() => document.querySelector('[data-field=\"num_inference_steps\"] input').value === '30'",
        timeout=5000,
    )
    remaining = json.loads(page.locator("#generate-settings-json").input_value())
    assert remaining["plugin_private"] == {"kept": True}
    assert "plugin_private" in page.text_content("#generate-unknown-count")


def test_switching_models_keeps_compatible_values(page):
    _open_generate(page)
    steps = _field(page, "num_inference_steps").locator("input")
    steps.fill("45")
    steps.press("Tab")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-i2v')")
    page.wait_for_function(
        "() => document.querySelector('#generate-model-title').textContent === 'Stub I2V'",
        timeout=10000,
    )
    page.wait_for_selector("#generate-inspector .ctl-field", timeout=10000)
    # 45 is compatible with the new model, so it is carried over
    assert _field(page, "num_inference_steps").locator("input").input_value() == "45"
    # the new model's own bounds replace the old ones
    assert _field(page, "video_length").locator("input").get_attribute("max") == "121"
    # and its capability appears where the old model had none
    assert page.locator("#generate-input-slots .input-slot").count() == 1


def test_preset_reports_what_it_changed_and_can_be_reverted(page):
    """ST17-13: loading a preset lists the parameters it changed, keeps the rest
    of the form untouched, and offers a one-click return to the previous values."""
    _open_generate(page)
    steps = _field(page, "num_inference_steps").locator("input")
    steps.fill("45")
    steps.press("Tab")
    page.fill("#generate-negative", "blurry")
    page.locator("#generate-load-preset").click()
    page.wait_for_selector("#generate-notice:not([hidden])", timeout=10000)
    assert "Preset changed 1 parameter" in page.text_content("#generate-notice-title")
    assert "num_inference_steps" in page.text_content("#generate-notice-text")
    page.wait_for_function(
        "() => document.querySelector('[data-field=\"num_inference_steps\"] input').value === '12'",
        timeout=5000,
    )
    # an edit the preset does not mention survives
    assert page.input_value("#generate-negative") == "blurry"
    page.locator("#generate-notice-revert").click()
    page.wait_for_function(
        "() => document.querySelector('[data-field=\"num_inference_steps\"] input').value === '45'",
        timeout=5000,
    )


def test_submit_sends_the_native_settings_object(page):
    _open_generate(page)
    _field(page, "num_inference_steps").locator("input").fill("45")
    _field(page, "num_inference_steps").locator("input").press("Tab")
    page.fill("#generate-prompt", "a lighthouse at dawn")
    page.evaluate("window.WanGPStudio.setView = window.WanGPStudio.setView; window.__submitted = null")
    page.locator("#generate-submit").click()
    page.wait_for_function("() => Boolean(window.__submitted)", timeout=10000)
    submitted = page.evaluate("() => window.__submitted")
    assert submitted["num_inference_steps"] == 45
    assert submitted["model_type"] == "stub-t2v"
    assert submitted["prompt"] == "a lighthouse at dawn"
    assert "plugin_private" not in submitted
