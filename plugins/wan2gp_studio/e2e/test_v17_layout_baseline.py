"""Studio 1.7 layout baseline (ST17-15).

Pixels are expensive to store and noisy to diff, so this suite records the
*geometry* that a visual review actually checks - pane widths, the navigation
band, the queue and dock heights - for every target resolution and view, and
fails when one of them drifts beyond a tolerance.

Write or refresh the baseline with:

    $env:STUDIO_BASELINE = "write"
    env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/e2e/test_v17_layout_baseline.py -q

The JSON is reviewable in a pull request; screenshots stay an on-demand artefact
(``STUDIO_VISUAL_DIR=_visual`` with ``test_v17_visual.py``).
"""
import json
import os

import pytest

from test_v17_inspector import STUB_SCRIPT, VIDEO_DETAIL
from test_v17_workflow_inspector import CATALOG

BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "baselines", "layout-1.7.json")
RESOLUTIONS = [
    (1920, 1080), (1600, 900), (1440, 900), (1366, 768),
    (1280, 720), (1024, 768), (768, 1024), (390, 844),
]
# Pane widths move by a few pixels when a font or a padding token changes; a
# real layout break moves them by tens. Tolerance is per metric kind.
TOLERANCE = {"width": 12, "height": 12, "count": 0}

PROBE = """() => {
    const box = (selector) => {
        const element = document.querySelector(selector);
        if (!element) return null;
        const rect = element.getBoundingClientRect();
        if (!rect.width && !rect.height) return null;
        return { w: Math.round(rect.width), h: Math.round(rect.height) };
    };
    return {
        nav: box('.sidebar'),
        topbar: box('.topbar'),
        workspace: box('.workspace'),
        preview: box('#generate-preview-panel'),
        params: box('.generate-prompt-panel'),
        modelPanel: box('.model-panel'),
        queue: box('#execution-drawer'),
        dock: box('#media-dock'),
        canvas: box('#workflow-canvas-host'),
        overflow: document.documentElement.scrollWidth - window.innerWidth
    };
}"""


def _load():
    if not os.path.exists(BASELINE):
        return {"version": 1, "cases": {}}
    with open(BASELINE, encoding="utf-8") as handle:
        return json.load(handle)


def _save(data):
    os.makedirs(os.path.dirname(BASELINE), exist_ok=True)
    with open(BASELINE, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=1, sort_keys=True)
        handle.write("\n")


def _write_mode():
    return os.environ.get("STUDIO_BASELINE", "").strip().lower() == "write"


def _record(case, metrics):
    """Keep the comparable numbers only: nulls and overflow are asserted elsewhere."""
    return {key: {"w": value["w"], "h": value["h"]} for key, value in metrics.items() if value}


def _open_generate(page):
    page.evaluate(STUB_SCRIPT, {"detail": VIDEO_DETAIL, "catalog": CATALOG})
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.evaluate("window.WanGPStudioGenerate.preset('stub-t2v')")
    page.wait_for_selector("#generate-inspector .ctl-field", state="attached", timeout=15000)


@pytest.mark.parametrize("width,height", RESOLUTIONS)
def test_layout_matches_the_recorded_baseline(page, width, height):
    page.set_viewport_size({"width": width, "height": height})
    tag = f"{width}x{height}"

    page.evaluate("window.WanGPStudio.setView('gallery')")
    page.wait_for_timeout(200)
    gallery = _record("gallery", page.evaluate(PROBE))

    _open_generate(page)
    page.wait_for_timeout(200)
    generate = _record("generate", page.evaluate(PROBE))

    page.route("**/api/workflow/catalog*", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps(CATALOG)))
    page.route("**/api/workflow/workflows", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps([])))
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_selector("#workflow-canvas-host", timeout=15000)
    page.frame_locator("#workflow-frame").locator("#nodeSearch").wait_for(state="visible", timeout=20000)
    page.wait_for_timeout(200)
    workflow = _record("workflow", page.evaluate(PROBE))

    actual = {"gallery": gallery, "generate": generate, "workflow": workflow}

    if _write_mode():
        data = _load()
        data["cases"][tag] = actual
        _save(data)
        return

    baseline = _load()
    assert baseline["cases"], f"no baseline recorded; run with STUDIO_BASELINE=write to create {BASELINE}"
    expected = baseline["cases"].get(tag)
    assert expected, f"{tag} missing from the baseline (re-record it)"

    problems = []
    for view, metrics in actual.items():
        for name, box in metrics.items():
            wanted = expected.get(view, {}).get(name)
            if wanted is None:
                problems.append(f"{view}.{name}: not in the baseline")
                continue
            for axis in ("w", "h"):
                if abs(box[axis] - wanted[axis]) > TOLERANCE["width"]:
                    problems.append(f"{view}.{name}.{axis}: {box[axis]} != {wanted[axis]}")
    assert not problems, "\n".join(problems)
