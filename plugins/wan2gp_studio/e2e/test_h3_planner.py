"""H3 review and explicit opt-in, using the existing browser harness."""
from test_spa_generate import MODEL_QWEN, expect, spa_browser, spa_server_url


def test_h3_planner(spa_browser, spa_server_url):
    base, _ = spa_server_url
    page = spa_browser.new_page(viewport={"width": 1280, "height": 900})
    submissions = []

    def model(route):
        data = route.fetch().json()
        data["model"]["architecture"] = "minimax_h3_ref2va_pruned"
        route.fulfill(json=data)

    def submit(route):
        submissions.append(route.request.post_data_json["settings"])
        route.fulfill(status=409, json={"detail": "Refresh the preview"})

    page.route(f"**/api/models/{MODEL_QWEN}", model)
    page.route("**/api/h3/preview", lambda route: route.fulfill(json={
        "model": "DaSiWa GXS3 v6 Turbo", "mode": "turbo", "checkpoint": {"quant": "W4A8"},
        "hardware": {"gpu": "RTX", "sm": 120, "ram_free": 5120, "vram_total": 12227, "vram_used": 512},
        "profile": 5, "basis": "heuristic", "attention": "sdpa", "reserve": 4096,
        "encoder": "auto", "vae": "auto", "patch": {"num_inference_steps": 8},
        "notes": [], "history": [], "approval": "checked",
    }))
    page.route("**/api/jobs", submit)
    try:
        page.goto(f"{base}/cockpit/#/generate")
        page.get_by_role("button", name="Check preset").click(timeout=15000)
        panel = page.get_by_role("region", name="H3 optimizer")
        expect(panel).to_contain_text("DaSiWa GXS3 v6 Turbo")
        expect(panel).to_contain_text("num_inference_steps → 8")
        assert not submissions
        page.set_viewport_size({"width": 360, "height": 720})
        assert panel.evaluate("el => el.scrollWidth <= el.clientWidth")
        panel.get_by_role("button", name="Run with this preset").click()
        expect(page.get_by_test_id("submit-error")).to_contain_text("Refresh the preview")
        assert submissions[0]["_cockpit_h3"] == "checked"
        page.get_by_test_id("generate-prompt").fill("changed")
        expect(panel.get_by_role("button", name="Run with this preset")).to_have_count(0)
    finally:
        page.close()
