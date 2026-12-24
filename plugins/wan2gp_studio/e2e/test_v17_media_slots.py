"""Studio 1.7 media inputs (ST17-08).

Slots must say which file they expect, reject the wrong kind with a reason, show
a preview and a readable value once attached, and never lose the settings they
belong to. The upload endpoint is stubbed so the test does not depend on the
harness's output folders.
"""
from test_v17_inspector import STUB_SCRIPT

I2V_DETAIL = {
    "model": {"name": "Stub I2V", "model_type": "stub-i2v-media"},
    "metadata": {"inputs": ["image", "text"], "outputs": ["video"], "fps": 16,
                 "frames_minimum": 1, "frames_maximum": 81, "frames_steps": 4},
    "defaults": {"model_type": "stub-i2v-media", "prompt": "", "resolution": "832x480",
                 "video_length": 81, "num_inference_steps": 20, "seed": -1, "batch_size": 1,
                 "image_guide": None},
    "presets": {"settings": []},
    "loras": {"supported": True, "loras": [], "count": 0},
}

UPLOAD_STUB = """
() => {
  const original = window.fetch;
  window.fetch = (url, options) => {
    if (String(url).includes("api/media/upload")) {
      return Promise.resolve(new Response(JSON.stringify({ item: {
        id: "m-1", path: "C:/media/seed.png", name: "seed.png", size: 2048, kind: "image" } }), {
        status: 200, headers: { "Content-Type": "application/json" } }));
    }
    return original(url, options);
  };
  return true;
}
"""


def _open_slots(page):
    page.evaluate(UPLOAD_STUB)
    page.evaluate(STUB_SCRIPT, {"detail": {"stub-i2v-media": I2V_DETAIL}, "catalog": {"models": []}})
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-i2v-media')")
    page.wait_for_selector('.input-slot-file[data-role="image"]', state="attached", timeout=15000)


def _slot(page):
    return page.locator('#generate-input-slots .input-slot[data-role="image"]')


def test_slot_rejects_a_file_of_the_wrong_kind(page):
    _open_slots(page)
    before = page.evaluate("() => window.WanGPStudioGenerate.currentSettings()")
    page.locator('.input-slot-file[data-role="image"]').set_input_files(
        {"name": "clip.mp4", "mimeType": "video/mp4", "buffer": b"not-an-image"})
    page.wait_for_function(
        "() => document.querySelector('#toast-region').textContent.includes('This slot takes image files')",
        timeout=5000)
    after = page.evaluate("() => window.WanGPStudioGenerate.currentSettings()")
    assert before.get("image_guide") == after.get("image_guide")
    assert _slot(page).locator(".input-slot-value").inner_text().strip() == "No file selected"


def test_attached_media_shows_a_preview_name_and_size(page):
    _open_slots(page)
    page.locator('.input-slot-file[data-role="image"]').set_input_files(
        {"name": "seed.png", "mimeType": "image/png", "buffer": b"png"})
    page.wait_for_selector('.input-slot-thumb[data-thumb="image"] img', timeout=10000)
    slot = _slot(page)
    assert "seed.png" in slot.locator(".input-slot-value").inner_text()
    assert "2 KB" in slot.locator(".input-slot-value").inner_text()
    assert "m-1/thumbnail" in slot.locator(".input-slot-thumb img").get_attribute("src")
    settings = page.evaluate("() => window.WanGPStudioGenerate.currentSettings()")
    assert settings["image_guide"] == "C:/media/seed.png"
    assert slot.locator(".input-slot-pick").inner_text().strip() == "Replace"
    assert slot.locator(".input-slot-clear").count() == 1


def test_clearing_a_slot_drops_the_key_and_the_preview(page):
    _open_slots(page)
    page.locator('.input-slot-file[data-role="image"]').set_input_files(
        {"name": "seed.png", "mimeType": "image/png", "buffer": b"png"})
    page.wait_for_selector('.input-slot-thumb[data-thumb="image"] img', timeout=10000)
    _slot(page).locator(".input-slot-clear").click()
    page.wait_for_function(
        "() => !document.querySelector('#generate-input-slots .input-slot-clear')", timeout=5000)
    settings = page.evaluate("() => window.WanGPStudioGenerate.currentSettings()")
    assert "image_guide" not in settings
    assert _slot(page).locator(".input-slot-value").inner_text().strip() == "No file selected"
    assert _slot(page).locator(".input-slot-thumb img").count() == 0
