"""Studio 1.7 Generate across model kinds (ST17-15).

The inspector must follow the selected model's capabilities, and editing must
survive a model switch and a view switch. Every case drives a stubbed
`/api/models/<type>` payload with a different metadata shape.
"""
from test_v17_inspector import STUB_SCRIPT, _field

IMAGE_DETAIL = {
    "model": {"name": "Stub Image", "model_type": "stub-image"},
    "metadata": {"inputs": ["text"], "outputs": ["image"]},
    "defaults": {"model_type": "stub-image", "prompt": "", "negative_prompt": "",
                 "resolution": "1024x1024", "num_inference_steps": 8, "seed": -1, "batch_size": 1},
    "presets": {"settings": []},
    "loras": {"supported": False, "loras": [], "count": 0},
}

AUDIO_DETAIL = {
    "model": {"name": "Stub Audio", "model_type": "stub-audio"},
    "metadata": {"inputs": ["text"], "outputs": ["audio"]},
    "defaults": {"model_type": "stub-audio", "prompt": "", "num_inference_steps": 12,
                 "seed": -1, "batch_size": 1, "temperature": 0.8},
    "presets": {"settings": []},
    "loras": {"supported": False, "loras": [], "count": 0},
}

# An audio model exposes its own native settings; temperature is one of the
# extra settings WanGP declares through the catalog.
AUDIO_CATALOG = {"models": [{
    "model_type": "stub-audio",
    "name": "Stub Audio",
    "capabilities": {"outputs": ["audio"], "inputs": ["text"]},
    "native_settings": [{"key": "temperature", "label": "Temperature", "type": "number",
                         "min": 0, "max": 2, "step": 0.1}],
    "defaults": {},
    "resolution_choices": [],
}]}


def _stub(page, details, catalog=None):
    page.evaluate(STUB_SCRIPT, {"detail": details, "catalog": catalog or {"models": []}})


def test_image_model_hides_video_controls(page):
    _stub(page, {"stub-image": IMAGE_DETAIL})
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-image')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=15000)
    assert _field(page, "num_inference_steps").locator("input").input_value() == "8"
    assert _field(page, "resolution").count() == 1
    # video-only parameters must not appear for an image model
    assert _field(page, "video_length").count() == 0
    assert _field(page, "force_fps").count() == 0
    assert page.locator("#generate-input-slots .input-slot").count() == 0


def test_audio_model_shows_its_own_parameters(page):
    _stub(page, {"stub-audio": AUDIO_DETAIL}, AUDIO_CATALOG)
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-audio')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=15000)
    assert _field(page, "num_inference_steps").locator("input").input_value() == "12"
    assert _field(page, "temperature").count() == 1
    assert _field(page, "video_length").count() == 0


def test_model_switch_keeps_compatible_values(page):
    _stub(page, {"stub-image": IMAGE_DETAIL, "stub-audio": AUDIO_DETAIL}, AUDIO_CATALOG)
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-image')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=15000)
    steps = _field(page, "num_inference_steps").locator("input")
    steps.fill("21")
    steps.press("Tab")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-audio')")
    page.wait_for_function(
        "() => document.querySelector('#generate-model-title').textContent === 'Stub Audio'", timeout=10000)
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=10000)
    # 21 means the same for the new model, so it is carried over
    assert _field(page, "num_inference_steps").locator("input").input_value() == "21"


def test_edits_survive_a_view_switch(page):
    _stub(page, {"stub-image": IMAGE_DETAIL})
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-image')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=15000)
    seed = _field(page, "seed").locator("input")
    seed.fill("777")
    seed.press("Tab")
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_timeout(300)
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=10000)
    assert _field(page, "seed").locator("input").input_value() == "777"
    settings = page.evaluate("() => window.WanGPStudioGenerate.currentSettings()")
    assert settings["seed"] == 777
