"""Studio 1.7 job feedback (ST17-12).

The Queue must say what a task is doing (stage), how far it is, why it failed,
and must not look idle while a cancellation is in flight. The queue module calls
`fetch` directly, so every state is driven through a fetch stub.
"""
STUB = """
(payload) => {
  const original = window.fetch;
  window.fetch = (url, options) => {
    const target = String(url);
    if (target.includes("api/tasks?summary=1")) {
      return Promise.resolve(new Response(JSON.stringify(payload.tasks), {
        status: 200, headers: { "Content-Type": "application/json" }
      }));
    }
    if (target.includes("/cancel")) {
      if (payload.hangCancel) return new Promise(() => {});
      return Promise.resolve(new Response(JSON.stringify({ status: "cancelling" }), {
        status: 200, headers: { "Content-Type": "application/json" }
      }));
    }
    return original(url, options);
  };
  window.__restoreFetch = () => { window.fetch = original; };
  return true;
}
"""

TASKS = [
    {"id": "job-run", "kind": "generation", "status": "running", "name": "wan2.1_t2v_14B",
     "progress": 42, "phase": "denoising", "message": "Denoising step 12/30",
     "outputs": [], "errors": [], "created_at": 1760000000, "media": []},
    {"id": "job-fail", "kind": "generation", "status": "failed", "name": "qwen_image",
     "progress": 100, "phase": "", "message": "", "errors": ["CUDA out of memory"],
     "outputs": [], "created_at": 1760000001, "media": []},
    {"id": "job-queued", "kind": "generation", "status": "queued", "name": "flux-dev",
     "progress": 0, "phase": "", "message": "", "errors": [],
     "outputs": [], "created_at": 1760000002, "media": []},
]


def _open(page, hang_cancel=False):
    page.evaluate(STUB, {"tasks": TASKS, "hangCancel": hang_cancel})
    page.evaluate("window.WanGPStudio.setView('queue')")
    page.wait_for_selector('#queue-view-list [data-task="job-run"]', timeout=15000)


def test_running_task_shows_stage_and_progress(page):
    _open(page)
    card = page.locator('#queue-view-list [data-task="job-run"]')
    assert card.locator(".queue-state").inner_text().strip() == "Running · denoising"
    bar = card.locator('.queue-progress[role="progressbar"]')
    assert bar.get_attribute("aria-valuenow") == "42"
    assert bar.get_attribute("aria-valuemax") == "100"
    assert bar.get_attribute("aria-label")
    assert card.locator(".queue-percent").inner_text().strip() == "42%"
    assert "42 percent" in card.get_attribute("aria-label")


def test_failure_reason_is_visible_and_not_truncated(page):
    _open(page)
    card = page.locator('#queue-view-list [data-task="job-fail"]')
    assert card.locator(".queue-state").inner_text().strip() == "Failed"
    message = card.locator(".queue-card-message")
    assert "danger" in (message.get_attribute("class") or "")
    assert "CUDA out of memory" in message.inner_text()
    assert message.get_attribute("title") == "CUDA out of memory"


def test_status_vocabulary_is_human_readable(page):
    _open(page)
    labels = page.eval_on_selector_all(
        "#queue-view-list .queue-state", "nodes => nodes.map(node => node.textContent.trim())")
    assert "Queued" in labels, labels
    assert "queued" not in labels, labels


def test_cancel_shows_cancelling_until_the_task_is_terminal(page):
    _open(page, hang_cancel=True)
    card = page.locator('#queue-view-list [data-task="job-run"]')
    card.locator("[data-cancel]").click()
    page.wait_for_function(
        "() => document.querySelector('#queue-view-list [data-task=\"job-run\"] .cancel-job').textContent.includes('Cancelling')",
        timeout=5000)
    assert card.locator(".cancel-job").is_disabled()
    assert card.locator(".queue-state").inner_text().strip().startswith("Cancelling")


RUN_TASKS = [
    {"id": "run-1", "kind": "workflow", "status": "running", "name": "Cinematic pass",
     "progress": 40, "phase": "Generate clip", "message": "", "outputs": [], "errors": [],
     "has_graph": True, "created_at": 1760000100, "media": []},
    {"id": "job-done", "kind": "generation", "status": "completed", "name": "qwen_image",
     "progress": 100, "phase": "", "message": "Done", "outputs": [],
     "errors": [], "created_at": 1760000101, "media": [{"id": "m1", "name": "a.png"}]},
]



def _open_filters(page, hang_cancel=False):
    page.evaluate(STUB, {"tasks": TASKS + RUN_TASKS, "hangCancel": hang_cancel})
    page.evaluate("window.WanGPStudio.setView('queue')")
    page.wait_for_selector('#queue-view-list [data-task="job-run"]', timeout=15000)


def test_workflow_run_shows_the_running_node_as_its_stage(page):
    _open_filters(page)
    card = page.locator('#queue-view-list [data-task="run-1"]')
    assert "Running · Generate clip" in card.locator(".queue-state").inner_text()


def test_queue_summary_counts_every_state(page):
    _open_filters(page)
    summary = page.text_content("#queue-summary")
    assert "3 active" in summary, summary
    assert "1 completed" in summary, summary
    assert "1 failed/cancelled" in summary, summary


def test_queue_filters_narrow_the_list(page):
    _open_filters(page)
    total = page.locator("#queue-view-list [data-task]").count()
    assert total == 5, total
    page.click('#queue-filters [data-queue-filter="active"]')
    page.wait_for_function("() => document.querySelectorAll('#queue-view-list [data-task]').length === 3", timeout=5000)
    page.click('#queue-filters [data-queue-filter="completed"]')
    page.wait_for_function("() => document.querySelectorAll('#queue-view-list [data-task]').length === 1", timeout=5000)
    assert "job-done" in page.locator("#queue-view-list [data-task]").first.get_attribute("data-task")
    assert page.get_attribute('#queue-filters [data-queue-filter="completed"]', "aria-pressed") == "true"
    page.click('#queue-filters [data-queue-filter="failed"]')
    page.wait_for_function("() => document.querySelectorAll('#queue-view-list [data-task]').length === 1", timeout=5000)
    page.click('#queue-filters [data-queue-filter="all"]')
    page.wait_for_function("() => document.querySelectorAll('#queue-view-list [data-task]').length === 5", timeout=5000)