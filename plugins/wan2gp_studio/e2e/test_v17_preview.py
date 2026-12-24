"""Studio 1.7 preview panel (ST17-17).

The generation screen must show results where they happen: a large stage for the
selected video/image/audio, kind filters, a filmstrip of recent results, and an
honest empty state when nothing has been generated yet.
"""
import json

from test_v17_inspector import STUB_SCRIPT, VIDEO_DETAIL
from test_v17_workflow_inspector import CATALOG

MEDIA = {"items": [
    {"id": "v1", "name": "clip-01.mp4", "kind": "video", "width": 1280, "height": 720,
     "duration": 5.0, "size": 8800000},
    {"id": "v2", "name": "clip-02.mp4", "kind": "video", "width": 640, "height": 480, "duration": 3.0},
    {"id": "i1", "name": "still-01.png", "kind": "image", "width": 1024, "height": 1024},
], "total": 3}

STUB = """
(payload) => {
  const original = window.fetch;
  window.fetch = (url, options) => {
    const target = String(url);
    if (target.includes("api/media?limit=24")) {
      return Promise.resolve(new Response(JSON.stringify(payload.media), {
        status: 200, headers: { "Content-Type": "application/json" } }));
    }
    return original(url, options);
  };
  return true;
}
"""


def _open(page, media=None):
    page.evaluate(STUB, {"media": media if media is not None else MEDIA})
    page.evaluate(STUB_SCRIPT, {"detail": VIDEO_DETAIL, "catalog": CATALOG})
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-t2v')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=15000)


def test_preview_shows_the_newest_result(page):
    _open(page)
    page.wait_for_selector("#preview-stage video", timeout=15000)
    stage = page.locator("#preview-stage video")
    assert "v1/file" in stage.get_attribute("src")
    assert "1280×720" in page.text_content("#preview-facts")
    assert "clip-01.mp4" in page.text_content("#preview-name")


def test_kind_filters_switch_the_stage(page):
    _open(page)
    page.wait_for_selector("#preview-stage video", timeout=15000)
    page.locator('#preview-kinds [data-kind="image"]').click()
    page.wait_for_selector("#preview-stage img", timeout=10000)
    assert "i1/file" in page.locator("#preview-stage img").get_attribute("src")
    page.locator('#preview-kinds [data-kind="video"]').click()
    page.wait_for_selector("#preview-stage video", timeout=10000)


def test_filmstrip_selects_a_result(page):
    _open(page)
    # the model outputs video, so the panel opens on the video filter
    page.wait_for_function("() => document.querySelectorAll('#preview-strip .preview-thumb').length >= 2", timeout=15000)
    thumbs = page.locator("#preview-strip .preview-thumb")
    assert thumbs.count() == 2, thumbs.count()
    page.locator('#preview-kinds [data-kind="all"]').click()
    page.wait_for_function("() => document.querySelectorAll('#preview-strip .preview-thumb').length === 3", timeout=10000)
    page.locator("#preview-strip .preview-thumb").nth(2).click()
    page.wait_for_selector("#preview-stage img", timeout=10000)
    assert "i1/file" in page.locator("#preview-stage img").get_attribute("src")
    assert "still-01.png" in page.text_content("#preview-name")

def test_empty_state_is_honest(page):
    _open(page, {"items": [], "total": 0})
    page.wait_for_selector("#preview-empty", timeout=15000)
    assert "No result yet" in page.text_content("#preview-empty")
    assert page.locator("#preview-strip").is_hidden()
