"""Studio 1.7 shell: top navigation, system popover, media dock (ST17-17).

The redesign is only acceptable if it does not cost functionality: navigation
stays one bar, the resource panel floats without reflowing the workspace, the
media dock opens on demand, and the queue stays visible on the generation
screen.
"""
import json

TELEMETRY = {
    "gpu": {"available": True, "name": "NVIDIA GeForce RTX 5070 Ti Laptop GPU",
            "utilization_percent": 88, "vram_used_mb": 1664, "vram_total_mb": 12227,
            "vram_percent": 13.5, "temperature_c": 79, "power_w": 124.9, "fan_percent": 42},
    "system": {"ram_used_mb": 29900, "ram_total_mb": 32160, "ram_percent": 93, "cpu_percent": 12.5},
    "process": {"rss_mb": 774, "cpu_percent": 3.2, "threads": 41},
    "studio": {"active_jobs": 0, "queued_jobs": 0},
    "timestamp": 1760000000,
    "sources": {"jobs": "session"},
}

STUB = """
(payload) => {
  const original = window.fetch;
  window.fetch = (url, options) => {
    const target = String(url);
    if (target.includes("api/telemetry")) {
      return Promise.resolve(new Response(JSON.stringify(payload.telemetry), {
        status: 200, headers: { "Content-Type": "application/json" } }));
    }
    if (target.includes("api/media?limit=24")) {
      return Promise.resolve(new Response(JSON.stringify(payload.media), {
        status: 200, headers: { "Content-Type": "application/json" } }));
    }
    return original(url, options);
  };
  return true;
}
"""

MEDIA = {"items": [
    {"id": "m1", "name": "clip-01.mp4"}, {"id": "m2", "name": "still-02.png"},
], "total": 2}


def _boot(page):
    page.evaluate(STUB, {"telemetry": TELEMETRY, "media": MEDIA})
    page.evaluate("window.WanGPStudio.setView('generate')")
    page.wait_for_timeout(400)


def test_navigation_is_a_single_top_bar(page):
    _boot(page)
    positions = page.evaluate("""() => {
        const ids = ['nav-dashboard','nav-generate','nav-workflow','nav-gallery','nav-models','nav-queue','nav-settings'];
        const boxes = ids.map((id) => { const el = document.getElementById(id); if (!el) return null;
            const r = el.getBoundingClientRect(); return { top: Math.round(r.top), h: Math.round(r.height), w: Math.round(r.width) }; });
        return boxes;
    }""")
    assert all(box and box["w"] > 20 and box["h"] > 20 for box in positions), positions
    tops = {box["top"] for box in positions}
    assert len(tops) == 1, f"navigation items are not on one row: {tops}"
    sidebar = page.evaluate("() => getComputedStyle(document.querySelector('.sidebar')).flexDirection")
    assert sidebar == "row"


def test_gpu_chip_opens_the_system_panel_without_reflow(page):
    _boot(page)
    before = page.locator(".generate-grid").bounding_box()
    page.click("#gpu-chip")
    page.wait_for_selector("#system-popover:not([hidden])", timeout=5000)
    page.wait_for_function("() => document.getElementById('pop-gpu').textContent.includes('%')", timeout=5000)
    assert page.get_attribute("#gpu-chip", "aria-expanded") == "true"
    assert "88%" in page.text_content("#pop-gpu")
    assert "GB" in page.text_content("#pop-vram")
    assert "79" in page.text_content("#pop-thermal")
    after = page.locator(".generate-grid").bounding_box()
    assert before["width"] == after["width"] and before["height"] == after["height"], (before, after)
    page.keyboard.press("Escape")
    page.locator("#system-popover").wait_for(state="hidden", timeout=5000)
    assert page.get_attribute("#gpu-chip", "aria-expanded") == "false"


def test_popover_closes_on_outside_click_and_close_button(page):
    _boot(page)
    page.click("#gpu-chip")
    page.wait_for_selector("#system-popover:not([hidden])", timeout=5000)
    page.click("#system-popover-close")
    page.locator("#system-popover").wait_for(state="hidden", timeout=5000)
    page.click("#gpu-chip")
    page.wait_for_selector("#system-popover:not([hidden])", timeout=5000)
    page.mouse.click(760, 130)  # workspace heading: outside the popover, no control under the pointer
    page.locator("#system-popover").wait_for(state="hidden", timeout=5000)


def test_help_popover_documents_the_shortcuts(page):
    _boot(page)
    page.click("#help-button")
    page.wait_for_selector("#help-popover:not([hidden])", timeout=5000)
    text = page.text_content("#help-popover")
    assert "Ctrl+G" in text and "Shift" in text and "Escape" in text.replace("Esc", "Escape") or "Esc" in text


def test_media_dock_expands_on_demand(page):
    _boot(page)
    assert page.locator("#media-dock-body").is_hidden()
    assert page.get_attribute("#media-dock-toggle", "aria-expanded") == "false"
    page.click("#media-dock-toggle")
    page.wait_for_selector("#media-dock.expanded", timeout=5000)
    page.wait_for_selector("#media-dock-body .dock-item, #media-dock-body .dock-empty", timeout=10000)
    assert page.get_attribute("#media-dock-toggle", "aria-expanded") == "true"
    items = page.locator("#media-dock-body .dock-item")
    assert items.count() == 2, items.count()
    page.click("#media-dock-toggle")
    page.wait_for_selector("#media-dock:not(.expanded)", timeout=5000)
    assert page.locator("#media-dock-body").is_hidden()


def test_queue_stays_visible_on_the_generation_screen(page):
    _boot(page)
    drawer = page.locator("#execution-drawer")
    assert drawer.is_visible()
    box = drawer.bounding_box()
    assert box["height"] > 40, box
    # the dock and the footer stay below it, nothing overlaps
    dock = page.locator("#media-dock").bounding_box()
    assert dock["y"] >= box["y"] + box["height"] - 1


def test_plugins_view_activates_without_a_page_error(page):
    """The health board used to throw `ReferenceError: S is not defined` because
    the module IIFE closed before renderHistory/loadHistory, so the whole view
    died on activation. Nothing may raise while switching to it."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.evaluate("window.WanGPStudio.setView('plugins')")
    page.wait_for_selector("#plugins-view:not([hidden])", timeout=10000)
    page.wait_for_timeout(800)
    assert not errors, errors
    assert page.locator("#plugins-history").count() == 1


def test_inspector_drawer_opens_and_closes_with_escape(page):
    """1366-1439px keeps the canvas but folds the inspector into a drawer."""
    page.set_viewport_size({"width": 1366, "height": 768})
    page.evaluate("window.WanGPStudio.setView('workflow')")
    page.wait_for_selector("#workflow-canvas-host", timeout=10000)
    toggle = page.locator("#inspector-toggle")
    assert toggle.is_visible()
    toggle.click()
    page.wait_for_selector("body.inspector-open", timeout=5000)
    assert toggle.get_attribute("aria-pressed") == "true"
    page.keyboard.press("Escape")
    page.wait_for_function("() => !document.body.classList.contains('inspector-open')", timeout=5000)
    assert toggle.get_attribute("aria-pressed") == "false"