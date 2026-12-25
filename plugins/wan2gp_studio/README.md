# WanGP Studio

WanGP Studio is a lightweight, full-screen plugin frontend for the existing WanGP runtime.

> **Studio 2.0.0 — React SPA at `/studio/`.**
> `/studio/` serves the React 19 + TypeScript SPA (source in `frontend/`, built output committed in `web/spa/`).
> Version is synchronized to `2.0.0` across `plugin_info.json`, `plugin.py`, the SPA top bar and Settings.
> Legacy removal completed after GPU acceptance (`plugins/wan2gp_studio/scripts/gpu_acceptance.py` -> PASS on RTX 5070 Ti)
> and LAN acceptance from a second physical device confirmed by the owner: `web/index.html`, `web/assets/*`,
> `workflow_compat.py` and `/api/workflow/*` are removed. Rollback tag `studio-v1.8-legacy` points to the pre-SPA state.
> Stage 1 delivers the application shell, navigation, live health/telemetry chips, and a live status Dashboard.
> Stage 2 delivers **Generate**: the parameter triad on `native_settings` (built without `wan2gp-wanflow-ui`, including
> model `custom_settings` dropdowns and `prompt_enhancer` choices), `Modified` / `From node` / `Not supported` states,
> factory-default resets that keep unknown keys and `studio_pose_camera`, presets with undo, media attachment slots
> (`image_refs` as a path list, `.gif` accepted as image, 512 MiB cap), two-way JSON with draft protection, a split Run
> button and global `jobsManager` subscriptions on `/api/jobs/{id}/events` with live progress mini-cards, toasts and
> automatic preview refresh from `/api/media`.
> Stage 3 delivers **3D Pose & Camera**: audited per-model `pose_targets` (`image_start`, `image_refs`, and raw `"V"`
> `image_guide` only where the core passes the map through without re-running DWPose/depth), a lazy-loaded R3F viewport
> mounted strictly while open (`frameloop="demand"`, OrbitControls and render targets disposed, `forceContextLoss()` on
> close), 17-joint hierarchy with anatomical angle limits, OpenPose COCO pose / linear-convention depth / silhouette /
> shaded map kinds rendered via MSAA `WebGLRenderTarget` and one reused pixel buffer, upload + `studio_pose_camera` v1
> round-trip and Workflow `poseCamera` storage.
> Stage 4 delivers **Queue** (unified `/api/tasks`, 5 s polling gated by tab visibility and active jobs, filters,
> thumbnails, phase/progress, Cancel/Repeat routing by `kind`/`engine`, "Показать граф в Workflow") and **Media Center**
> (hard 3-page / 600-card RAM window over `PAGE = 200`, virtual DOM window of ~25–45 cards for thousands of files,
> selection ≤ 1000, filters/sort/search, lightbox with metadata + SendTo handoff links + "В Generate" / "В Workflow",
> Upload Center with 2 parallel XHR, preflight validation, retry/cancel and drain-triggered refresh, MediaPickerDialog
> on Generate slots, and a click-to-expand bottom media dock that loads 24 items once without self-polling).
> Stage 5A/5B deliver the native **Workflow** engine and editor: own graph IR/validator/topological sort, safe JSON
> stores (`graphs`/`blocks`), ComfyUI import/export with `unsupported_nodes` reports, executor on `Session.submit_task`
> (`native_settings`, service keys like `poseCamera` excluded from task settings), `GraphRunner` (`MAX_ACTIVE_RUNS = 3`,
> serialized VRAM release under lock, `partial` outputs on cancel, 400-event buffer and SSE `event: end`), full
> `/api/graph/*` routes independent of `wan2gp-wanflow-ui`, and a lazy-loaded React Flow editor (`WorkflowView` chunk)
> with typed colored `Handle` ports, cycle/type guard `isValidConnection`, `ParameterForm` inspector with `From node`
> badges for connected ports/config ports, node-level 3D Pose & Camera (`params.poseCamera`), Validate jump-to-node,
> library/blocks/templates CRUD, Studio/ComfyUI export, JSON import report, SSE `useRunStream` per-node status badges,
> Cancel/Repeat and run outputs panel.
> Stage 6 delivers the remaining workspaces, each lazy-loaded: **Models** (30 s staleTime catalog cache, search/family/output/availability
> filters, manual Refresh, detail panel with file availability, presets and LoRA inventory, Open in Generate and Use in Workflow),
> **Dashboard** (runtime/model output/GPU/environment cards, active tasks and latest 8 media with thumbnails, 5 s visibility-gated
> polling active only on screen), **Resource Center** + **SystemPopover** (CPU/RAM/VRAM/GPU/temperature cards with `unavailable` badges
> and own SVG sparklines of the last 60 samples, one shared 2 s poller only while Resources is open or the popover is open, 15 s GPU chip
> with colour indicator, full `visibilityState === "hidden"` suppression), **Plugin Health** (`/api/plugins/health` table with state
> badges and `wangp_compatible`, background scan indicator, manual refresh via `/api/plugins/health/refresh` and 2 s polling bounded
> to 30 s with a manual-refresh hint, never auto-updates code), and **Settings** (`/api/environment` integration registry with L1/L2
> levels, licenses and capabilities, core/plugin versions, resolved API base URL, WanGP UI `/` link, and license texts via
> `/api/licenses`).
> Stage 7 completes cutover and acceptance: version `2.0.0`, SSE reconnect on both `Last-Event-ID` header and `?cursor=`
> for jobs and graph runs, responsive `< 1025px` layout without horizontal scroll on Generate/Workflow/Queue/Media Center,
> real GPU acceptance and LAN sign-off, and legacy removal. Memory budget verification (`e2e/test_spa_memory_budgets.py`)
> measured real Chromium renderer WorkingSet and post-GC JS heap: cold Generate ~106 MiB RSS / 9.5 MiB heap with zero
> WebGL canvases (plan target 120-180 MiB); Workflow with 30 nodes ~125 MiB RSS / 9.5 MiB heap, zero iframes and no per-node
> ParameterForm (target 140-220 MiB); Media Center with 2400 items keeps 30 DOM cards and an unchanged 9.5 -> 9.5 MiB heap.
> - Rebuild SPA after editing `frontend/src/`: `cd plugins/wan2gp_studio/frontend && npm ci && npm run build` (also run `npm test` for Vitest).
> - Rollback point before cutover: git tag `studio-v1.8-legacy`.

## Design constraints

- Does not call shared.api.init() and does not start a second generation runtime.
- Uses self.deepy.web_session() to submit work to the already-running WanGP WebUI queue.
- Keeps one lazy session per plugin app instance.
- Does not retain preview PIL images or MP4 preview bytes in backend memory.
- Uses static HTML, CSS and JavaScript; no second frontend server, bundler process, charting stack or animation runtime is required.
- Model metadata, defaults, schemas, presets and LoRAs are read from the installed WanGP API rather than a hard-coded model catalogue.

## Installation

1. Copy plugins/wan2gp_studio into the WanGP plugins directory.
2. In WanGP Plugin Manager, enable WanGP Studio.
3. Restart WanGP.
4. Open /studio/ on the same WanGP host.

The web app is registered through WAN2GPPlugin.register_web_app() and is served by the existing WanGP server behind its authentication. The plugin metadata declares WanGP 18.84 as its minimum supported version, matching the API surface used by this implementation.

## Scope (current: v1.6.1)

WanGP Studio 1.6.1 covers the Dashboard, Workflow (node canvas with graph editing, persistence, multi-node execution and import/export), Media Center (gallery, lightbox, upload, Worlds), Models (availability, presets, LoRA inventory), Resources (live RAM/VRAM telemetry), Plugin Health (installed-vs-upstream board) and Jobs/Queue (Studio-submitted jobs, repeat, run history). The bullets below describe the original v0.1 bootstrap that the later milestones extended.

- Dynamic model catalogue with basic search and output-type filters.
- Per-model inspection: definition, metadata, capability schema, local model-file availability, native defaults, presets/profiles and installed LoRA inventory.
- Loading a native WanGP preset/profile into the full settings editor.
- Editable full settings JSON with prompt shortcut.
- Single-task submission through the native WanGP queue.
- Job progress, status, completion, errors and cancellation through the existing API.
- SSE progress stream with keep-alive comments and a bounded in-memory job history (maximum 50 queued/running Studio jobs).
- Media Center discovery API: the four WanGP output roots, dedicated workspace folders and optional workflow outputs, with embedded metadata, World manifest summaries and thumbnails from the shared Deepy engine.
- Incremental media index: a rescan only re-lists the directories whose mtime changed (new/deleted/renamed children); a full reconcile runs on forced rescans and at least every 60 s, so in-place overwrites are picked up there. `GET /api/media/roots` reports the last scan (`mode`, visited/reused directories, duration).
- Bounded gallery memory: the browser keeps only a window of pages around the viewport (`KEEP_PAGES`), renders skeletons for pages being fetched and refetches evicted pages when scrolling back; selection is capped at 1000 ids. The 10k-file benchmark (`STUDIO_MEDIA_BENCH=1`) measures cold scan, incremental reuse, reconcile, query variants and backend RSS.
- Upload Center: drop/browse uploads run as a bounded-parallelism queue (2 concurrent), with per-file XHR progress, per-file failure reasons, retry, cancel and a gallery refresh once the queue drains.
- Real SendTo hand-off: Studio reads the target plugin's `sendto.json` manifest (the same contract the SendTo plugin uses), parks a one-shot hand-off id, and opens the WanGP UI with `?studio_sendto=<id>`. A hidden Studio control in the main Gradio UI receives the live session `state`, appends `{"path", "slot"}` to the manifest's `inbox_key`, and the injected JS selects the target tab so the plugin drains the frame into the chosen slot (Image Suite: Img2Img / MultiCanvas / Modify). No code is copied from the target plugin; without the bridge or the plugin the UI degrades to a copied path. Targets are filtered by the manifest's `accepts` kinds and the plugin's enabled state on both the UI and the API side.

> Historical pre-2.0 notes (v1.7 vanilla Generate inspector, vendored WanFlow canvas and classic views) were removed
> from this README along with the legacy files; see tag `studio-v1.8-legacy` for their original descriptions.

## API routes

- GET /studio/api/health
- GET /studio/api/models
- GET /studio/api/models/{model_type}
- GET /studio/api/models/{model_type}/settings?setting_id=... (loads a native preset/profile)
- GET /studio/api/jobs
- POST /studio/api/jobs with {"settings": {...WanGP settings...}}
- GET /studio/api/jobs/{job_id}
- GET /studio/api/jobs/{job_id}/events (SSE)
- POST /studio/api/jobs/{job_id}/cancel
- GET /studio/api/media?kind=&q=&sort=&limit=50&offset=0 (indexes the WanGP output roots)
- GET /studio/api/media/roots (scan stats and the roots being indexed)
- GET /studio/api/media/{media_id} (file facts and embedded metadata; Worlds add a manifest summary)
- GET /studio/api/media/{media_id}/thumbnail (JPEG from the shared Deepy thumbnail engine)
- GET /studio/api/media/{media_id}/file (streams the original file for previews and downloads)
- POST /studio/api/media/upload (multipart `file`; copies into the matching WanGP output root)
- POST /studio/api/media/{media_id}/sendto with {"plugin", "slot"} (parks a one-shot hand-off and returns a `/?studio_sendto=` URL; see below)
- GET /studio/api/sendto/targets (SendTo-capable plugins from their `sendto.json` manifests, plus bridge availability)
- GET /studio/api/sendto/{handoff_id} (hand-off status: pending / consumed / expired)
- DELETE /studio/api/media/{media_id}?confirm=true (removes the file and its .json sidecar)
- GET /studio/api/environment (capability registry: plugin states, integration levels, licenses)
- GET /studio/api/plugins/health[?wait=1] (installed-vs-upstream state per plugin: version, fork/divergence flags, local commits, remote reachability; `wait=1` also contacts remotes once)
- POST /studio/api/plugins/health/refresh (background upstream scan, cooldown-limited)
- GET /studio/api/graph/status | /catalog | /templates
- GET /studio/api/graph/workflows | POST /studio/api/graph/workflows | PUT /studio/api/graph/workflows/{slug} | DELETE .../{slug}
- GET /studio/api/graph/workflows/{slug}/export?format=studio|comfyui
- POST /studio/api/graph/import | /validate | /blocks (DELETE /blocks/{block_id})
- POST /studio/api/graph/runs with {graph, inputs}; GET /runs/{run_id}; GET /runs/{run_id}/events (SSE); POST /runs/{run_id}/cancel and /repeat

Legacy `/studio/api/workflow/*` routes are removed (404).

## Workflow editor and engine

The Workflow view is a React Flow editor (`@xyflow/react`) backed by Studio's own graph engine in `graph/` and the
`/studio/api/graph/*` routes. It does not require `wan2gp-wanflow-ui` and vendors no external canvas code. Graphs use
Studio IR (`wan2gp-studio-graph` v1) stored in `<workspaces>/studio/graphs/`, with user blocks in `<workspaces>/studio/blocks/`
and runs persisted in `<workspaces>/studio/studio_runs.json` (`engine: "studio-native"`). ComfyUI JSON import/export is
built in; old WanFlow-era JSON is normalized on import by the IR layer.

## Testing

Run the suites with the repo venv:

- `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests -q`
- `python -m playwright install chromium && python -m pytest plugins/wan2gp_studio/e2e -q` (SPA browser E2E: a real uvicorn server + headless Chromium covering Generate, Workflow, Queue/Media, Pose & Camera, system views, SSE cutover/resume and memory budgets).
- `python plugins/wan2gp_studio/scripts/gpu_acceptance.py` — end-to-end GPU acceptance against the live API (defaults: `flux2_klein_4b` and `flux2_klein_base_4b`, 4 steps): run 1 cancels mid-denoise, runs 2–3 switch models back and forth, VRAM must return to the baseline; non-zero exit code on any failed checkpoint. Last verified PASS on RTX 5070 Ti Laptop 12 GB with VRAM drift <= 0.02 GiB.

- The core test run installs pinned test dependencies, including `diffusers==0.36.0` — `shared.utils` imports it at package init, so a missing diffusers fails at collection.

## Documentation

- [User guide](docs/USER_GUIDE.md) — install/upgrade, views, gallery, workflow, resources.
- [Integration and compatibility](docs/INTEGRATION.md) — L1/L2/L3 matrix, capability registry, degradation rules.
- [Troubleshooting](docs/TROUBLESHOOTING.md) — 404/401/503/422, NVML, empty gallery, known issues.

## WanGP attribution

WanGP Studio is an integration built on WanGP. It does not replace or redistribute the WanGP generation engine. Keep the WanGP attribution and applicable license notices intact.
