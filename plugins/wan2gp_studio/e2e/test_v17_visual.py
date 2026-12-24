"""Studio 1.7 visual acceptance (ST17-15).

Every resolution from the spec is checked for the things a screenshot review
catches: no horizontal overflow, no primary action pushed out of the viewport,
no overlapping primary actions, and an inspector that stays reachable.

Screenshots are produced on demand - set ``STUDIO_VISUAL_DIR`` to a folder (for
example ``STUDIO_VISUAL_DIR=_visual``) and they are written there for the
release review. The checks themselves run everywhere and need no baseline
images, so this suite is safe in CI.
"""
import json
import os

import pytest

from test_v17_inspector import STUB_SCRIPT, VIDEO_DETAIL
from test_v17_workflow_inspector import CATALOG

RESOLUTIONS = [
    (1920, 1080), (1600, 900), (1440, 900), (1366, 768),
    (1280, 720), (1024, 768), (768, 1024), (390, 844),
]

LAYOUT_PROBE = """() => {
  const doc = document.documentElement;
  const rect = (selector) => {
    const el = document.querySelector(selector);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return null;
    return { x: r.x, y: r.y, w: r.width, h: r.height, bottom: r.bottom, right: r.right };
  };
  return {
    overflow: doc.scrollWidth - window.innerWidth,
    viewport: { w: window.innerWidth, h: window.innerHeight },
    run: rect("#run-generation"),
    submit: rect("#generate-submit"),
    navQueue: rect("#nav-queue"),
    inspectorToggle: rect("#inspector-toggle"),
    generateInspector: rect("#generate-inspector"),
    canvas: rect("#workflow-canvas-host"),
    galleryGrid: rect("#gallery-grid, .media-grid, #gallery-list")
  };
}"""


def _shots_dir():
    target = os.environ.get("STUDIO_VISUAL_DIR")
    if not target:
        return None
    path = target if os.path.isabs(target) else os.path.join(os.getcwd(), target)
    os.makedirs(path, exist_ok=True)
    return path


def _check_viewport(label, probe):
    width, height = probe["viewport"]["w"], probe["viewport"]["h"]
    assert probe["overflow"] <= 1, f"{label}: horizontal overflow of {probe['overflow']}px"
    for name in ("run", "submit", "navQueue", "inspectorToggle"):
        box = probe[name]
        if not box:
            continue
        assert box["bottom"] <= height + 1, f"{label}: {name} below the viewport ({box['bottom']} > {height})"
    # Primary actions must be fully inside the viewport. A nav item may live in a
    # horizontally scrollable strip, so it only has to be reachable there.
    for name in ("run", "submit"):
        box = probe[name]
        if not box:
            continue
        assert box["right"] <= width + 1, f"{label}: {name} clipped on the right ({box['right']} > {width})"
    # primary actions must not overlap each other
    primary = [(name, probe[name]) for name in ("run", "submit") if probe[name]]
    for index, (name_a, box_a) in enumerate(primary):
        for name_b, box_b in primary[index + 1:]:
            overlap_x = min(box_a["right"], box_b["right"]) - max(box_a["x"], box_b["x"])
            overlap_y = min(box_a["bottom"], box_b["bottom"]) - max(box_a["y"], box_b["y"])
            assert not (overlap_x > 1 and overlap_y > 1), f"{label}: {name_a} overlaps {name_b}"


def _shot(page, directory, name):
    if directory:
        page.screenshot(path=os.path.join(directory, name), full_page=False)


@pytest.mark.parametrize("width,height", RESOLUTIONS)
def test_layout_holds_at_every_target_resolution(page, width, height):
    directory = _shots_dir()
    page.set_viewport_size({"width": width, "height": height})
    tag = f"{width}x{height}"

    page.evaluate("window.WanGPStudio.setView('gallery')")
    page.wait_for_timeout(250)
    probe = page.evaluate(LAYOUT_PROBE)
    _check_viewport(f"gallery {tag}", probe)
    _shot(page, directory, f"gallery-{tag}.png")

    page.evaluate(STUB_SCRIPT, {"detail": VIDEO_DETAIL, "catalog": CATALOG})
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-t2v')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=15000)
    # reachability, not just existence: on a phone the inspector lives below the
    # fold and must come into view when the user scrolls to it.
    page.locator("#generate-inspector").scroll_into_view_if_needed()
    page.wait_for_timeout(150)
    probe = page.evaluate(LAYOUT_PROBE)
    _check_viewport(f"generate {tag}", probe)
    inspector = probe["generateInspector"]
    assert inspector and inspector["w"] > 120 and inspector["h"] > 40, f"generate {tag}: inspector collapsed {inspector}"
    # A tall panel cannot fit in one screen; what matters is that scrolling to it
    # puts it inside the viewport (the panel body scrolls on its own).
    assert inspector["y"] < height and inspector["bottom"] > 0, f"generate {tag}: inspector unreachable {inspector}"
    _shot(page, directory, f"generate-{tag}.png")

    page.route("**/api/workflow/catalog*", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps(CATALOG)))
    page.route("**/api/workflow/workflows", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps([])))
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_selector("#workflow-canvas-host", timeout=15000)
    page.frame_locator("#workflow-frame").locator("#nodeSearch").wait_for(state="visible", timeout=20000)
    page.wait_for_timeout(200)
    probe = page.evaluate(LAYOUT_PROBE)
    _check_viewport(f"workflow {tag}", probe)
    canvas = probe["canvas"]
    assert canvas and canvas["h"] >= 170, f"workflow {tag}: canvas collapsed to {canvas}"
    _shot(page, directory, f"workflow-{tag}.png")
