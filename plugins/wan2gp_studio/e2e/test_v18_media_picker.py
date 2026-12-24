"""Workflow input nodes must be able to hold a real media file.

Before this test the canvas inspector only offered a runtime slot number, so a
reference image or reference video could not be chosen anywhere in the
Workflow view.
"""

import base64

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _open_workflow(page):
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_selector("#workflow-canvas-host", timeout=10000)
    return page.frame_locator("#workflow-frame")


def _add_input_node(page, frame, kind, path):
    """The canvas installs its message listener after the frame loads, so keep
    asking until the node shows up instead of guessing a single delay."""
    for _ in range(30):
        page.evaluate("([kind, path]) => window.WanGPStudioCanvas.addMediaInput(kind, path)", [kind, path])
        try:
            frame.locator("[data-node-id]").first.wait_for(timeout=400)
            return
        except Exception:
            continue
    raise AssertionError("the canvas did not create the input node")


def test_input_node_picks_a_file_through_the_host(page):
    frame = _open_workflow(page)
    _add_input_node(page, frame, "image", "")
    # The sandboxed canvas cannot upload by itself: it asks the host, which owns
    # the media helper. Only the upload is stubbed, so the bridge is tested.
    page.evaluate(
        """() => {
            window.WanGPStudioMedia = {
                acceptFor: () => 'image/*',
                upload: async (file) => ({ id: 'media-1', path: 'C:/studio/uploaded_' + file.name, name: file.name, size: 1, kind: 'image' }),
            };
        }"""
    )
    frame.locator("#editMediaPick").wait_for(timeout=10000)
    with page.expect_file_chooser() as chooser:
        frame.locator("#editMediaPick").click()
    chooser.value.set_files({"name": "ref.png", "mimeType": "image/png", "buffer": PNG})
    frame.locator("#editMediaPath").wait_for(timeout=10000)
    page.wait_for_function(
        "() => document.querySelector('#workflow-frame') !== null"
    )
    for _ in range(40):
        if frame.locator("#editMediaPath").input_value() == "uploaded_ref.png":
            break
        page.wait_for_timeout(100)
    assert frame.locator("#editMediaPath").input_value() == "uploaded_ref.png"
    assert frame.locator("#editSlot").is_disabled()


def test_clearing_the_file_returns_to_the_runtime_slot(page):
    frame = _open_workflow(page)
    _add_input_node(page, frame, "image", "C:/kept.png")
    frame.locator("#editMediaClear").wait_for(timeout=10000)
    assert frame.locator("#editMediaPath").input_value() == "kept.png"
    assert frame.locator("#editSlot").is_disabled()
    frame.locator("#editMediaClear").click()
    for _ in range(40):
        if frame.locator("#editSlot").is_enabled():
            break
        page.wait_for_timeout(100)
    assert frame.locator("#editMediaPath").input_value() == ""
    assert frame.locator("#editSlot").is_enabled()
