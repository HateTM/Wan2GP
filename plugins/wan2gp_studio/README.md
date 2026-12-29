# WanGP Cockpit

WanGP Cockpit is a full-screen workspace for the existing WanGP runtime: a React single-page app served by the WanGP server at `/cockpit/`, backed by a FastAPI plugin that submits work to the already-running WanGP queue.

> **Workflow engine — 2026-12-26: step memoization (WF-006).**
> - **Reuse cached outputs** (toolbar toggle, off by default): an unchanged node takes the output of its earlier run instead of running. A node is unchanged when its content hash — node type, enabled flag, params as the executor uses them and the hashes of the nodes it depends on — matches and the files it was produced from are untouched. Nodes with a random seed (`seed < 0`, or no seed for a generation node) always run, and so does everything they feed.
> - **Retry from failed node** continues a failed or cancelled run from the node it stopped at, keeping the outputs of the nodes it completed.
> - **Run up to this node** (node context menu or inspector) runs a node and its dependencies only; the other nodes are reported as `excluded`.

> **Cockpit 2.1.0 — 2026-12-26: rename and fixes.**
> - The plugin is renamed from WanGP Studio to WanGP Cockpit and the SPA moves from `/studio/` to `/cockpit/` (see the note below).
> - Cockpit is an app inside the WanGP UI: the **WanGP Cockpit** tab embeds the SPA in a same-origin iframe, and `app_url` + `fullscreen` in `plugin_info.json` let the Plugin Manager open it. Framing by the same origin is therefore allowed (`X-Frame-Options: SAMEORIGIN`, `Content-Security-Policy: frame-ancestors 'self'`), and the page polls nothing while its WanGP tab is hidden.
> - Workflow inspector: `edit_video` nodes get the model form; the frontend no longer lists the non-existent `extend_video`.
> - `release_model()` no longer carries the orphaned WanFlow gate and returns `None` again.
> - `.avif` is refused before upload, matching the server's image types.
> - Plugin Health shows the `no-upstream-ref` state in its legend.
> - The E2E cutover test picks the esbuild binary of the current platform, so the suite runs on Linux.
> - Minimum WanGP version is now 19.0 (was 18.84): the app tab relies on the core's app navigation.
> - Documentation rewritten for the React SPA (see Documentation).

> **Renamed from WanGP Studio on 2026-12-26.** The name "WanGP Studio" belongs to the Omar92 plugin listed in the upstream `plugins.json` catalogue (`gitlab.com/ooomar92/wangp-studio`), whose public edition is also served at `/studio`. Cockpit therefore has a new name and a new address. Nothing else moved:
>
> - The plugin folder stays `plugins/wan2gp_studio` (Python package `wan2gp_studio`, class `WanGPStudioPlugin`).
> - State stays in `<workspaces>/studio/` (`studio_jobs.json`, `studio_runs.json`, `graphs/`, `blocks/`), so saved graphs, blocks and history keep working.
> - Internal identifiers keep their names: the `STUDIO_*` environment variables, the `studio-api-base` meta tag, the `studio_sendto` hand-off parameters, the `studio_pose_camera` and `poseCamera` settings keys, the `wan2gp-studio-graph` IR id and the `studio` export format.
> - Bookmarks to `/studio/` must be changed to `/cockpit/`.

> **Cockpit 2.0.0 (2026-12-25) — React SPA.**
> `/cockpit/` serves the React 19 + TypeScript SPA (source in `frontend/`, built output committed in `web/spa/`).
> The version is synchronized across `plugin_info.json`, `plugin.py` and the health response shown by the SPA top bar and Settings.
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
> library/blocks/templates CRUD, `studio`/ComfyUI export, JSON import report, SSE `useRunStream` per-node status badges,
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
> - Rebuild SPA after editing `frontend/src/`: `cd plugins/wan2gp_studio/frontend && npm ci && npm run build` (also run `npm test` for Vitest and `npm run typecheck`).
> - Rollback point before cutover: git tag `studio-v1.8-legacy`.

## Design constraints

- Does not call shared.api.init() and does not start a second generation runtime.
- Uses self.deepy.web_session() to submit work to the already-running WanGP WebUI queue.
- Keeps one lazy session per plugin app instance.
- Does not retain preview PIL images or MP4 preview bytes in backend memory.
- The frontend is a React 19 + TypeScript SPA built with Vite. The build output is committed in `web/spa/`, so WanGP only serves static files: no second frontend server, Node process or bundler runs at runtime.
- The SPA is embedded in a WanGP tab through a same-origin iframe, the convention of Showrunner and Soulmancer. Responses allow framing by the same origin only, the page polls nothing while its WanGP tab is hidden, and links that leave Cockpit open a new browser tab.
- Workflow runs on Cockpit's own graph engine in `graph/`; it does not depend on `wan2gp-wanflow-ui`.
- Model metadata, defaults, schemas, presets and LoRAs are read from the installed WanGP API rather than a hard-coded model catalogue.

## Installation

1. The plugin ships with this fork as `plugins/wan2gp_studio`.
2. In WanGP Plugin Manager, enable WanGP Cockpit.
3. Restart WanGP. The startup log prints `Loaded App: WanGP Cockpit (from wan2gp_studio)` and then `WanGP Cockpit App: http://<host>:<port>/cockpit/`.
4. Open the **WanGP Cockpit** tab in the WanGP UI. `http://<host>:<port>/cockpit/` opens that tab in full screen. The SPA document itself is `/cockpit/?embedded=1`, which is what the tab's iframe loads.

The web app is registered through `WAN2GPPlugin.register_web_app(WEB_PATH)` (`WEB_PATH = "/cockpit"` in `plugin.py`) and is served by the existing WanGP server behind its authentication. The plugin also declares the WanGP tab `wan2gp_cockpit_app` (`add_tab`) and, in `plugin_info.json`, `app_url: /cockpit` with `fullscreen: true`. WanGP builds Cockpit's entry among its apps from these three values and refuses to load the plugin if they disagree. The plugin metadata declares WanGP 19.0 as its minimum supported version: the embedded tab needs the app navigation the core introduced in v19.

## Scope (current: 2.1.0)

Cockpit is a single-page app with ten sections, all reachable from the top navigation bar and by hash:

| Section | Hash | What it does |
|---|---|---|
| **Dashboard** | `#/dashboard` | Runtime, model output, GPU and environment cards, active tasks and the latest media |
| **Generate** | `#/generate` | Model picker, prompts, parameter form, presets, media slots, JSON editor, 3D Pose & Camera and Run |
| **Workflow** | `#/workflow` | React Flow node editor over the native `graph/` engine, with a library of graphs, templates and blocks |
| **Scene Studio** | `#/scene-studio` | Native 18+ H3 Ref2Vid storyboard and prompt builder; **Send to Generate** selects an available H3 Ref2VA model and fills the prompt |
| **Media Center** | `#/gallery` | Gallery of WanGP outputs with search, filters, lightbox, upload and SendTo |
| **Queue** | `#/queue` | Unified list of generation jobs and workflow runs with progress, Cancel and Repeat |
| **Models** | `#/models` | Model catalogue with availability, presets and LoRA inventory |
| **Resource Center** | `#/resources` | Live CPU / RAM / VRAM / GPU telemetry |
| **Plugins** | `#/plugins` | Plugin Health: installed-vs-upstream state of every plugin |
| **Settings** | `#/settings` | Versions, API base URL, integration registry and license texts |

Backend behaviour worth knowing:

- Job progress, status, completion, errors and cancellation go through the existing WanGP API. Each job keeps a bounded SSE event history, and at most 50 queued or running jobs are admitted (HTTP 429 beyond that).
- Media Center discovery API: the four WanGP output roots, dedicated workspace folders and workflow outputs, with embedded metadata, World manifest summaries and thumbnails from the shared Deepy engine.
- Incremental media index: a rescan only re-lists the directories whose mtime changed (new/deleted/renamed children); a full reconcile runs on forced rescans and at least every 60 s, so in-place overwrites are picked up there. `GET /api/media/roots` reports the last scan (`mode`, visited/reused directories, duration).
- Upload Center: drop/browse uploads run as a bounded-parallelism queue (2 concurrent), with per-file XHR progress, per-file failure reasons, retry, cancel and a gallery refresh once the queue drains.
- Real SendTo hand-off: Cockpit reads the target plugin's `sendto.json` manifest (the same contract the SendTo plugin uses), parks a one-shot hand-off id, and opens the WanGP UI with `?studio_sendto=<id>`. A hidden control in the main Gradio UI receives the live session `state`, appends `{"path", "slot"}` to the manifest's `inbox_key`, and the injected JS selects the target tab so the plugin drains the frame into the chosen slot (Image Suite: Img2Img / MultiCanvas / Modify). No code is copied from the target plugin; without the bridge or the plugin the UI degrades to a copied path. Targets are filtered by the manifest's `accepts` kinds and the plugin's enabled state on both the UI and the API side.

> Historical pre-2.0 notes (v1.7 vanilla Generate inspector, vendored WanFlow canvas and classic views) were removed
> from this README along with the legacy files; see tag `studio-v1.8-legacy` for their original descriptions.

## State on disk

- `<workspaces>/studio/studio_jobs.json` and `<workspaces>/studio/studio_runs.json` — finished generation jobs and workflow runs (bounded history used by Queue). Each workflow run also keeps the outputs of the nodes it completed (`node_outputs`), which later runs reuse.
- `<workspaces>/studio/graphs/` and `<workspaces>/studio/blocks/` — saved graphs and reusable blocks.
- `<workspaces>/studio/graph_outputs/` — outputs of workflow runs, with `<file>.studio.json` sidecars.
- `<workspaces>/studio_plugin_health.json` — summary of the latest Plugin Health scan.

## API routes

All routes are relative to the mount point, so the full path is `/cockpit` + the route below. In a running WanGP, `/cockpit/` is the launch page that opens the Cockpit tab; the SPA shell is `GET /cockpit/?embedded=1` and its committed assets are under `GET /cockpit/assets/<file>`. The tests mount the app without the WanGP navigation middleware, so there `/cockpit/` answers with the shell directly.

- `GET /api/health`
- `GET /api/models`
- `GET /api/models/summary`
- `GET /api/models/{model_type}`
- `GET /api/models/{model_type}/settings?setting_id=...` (loads a native preset/profile)
- `GET /api/jobs`
- `POST /api/jobs` with `{"settings": {...WanGP settings...}}`
- `GET /api/jobs/{job_id}`
- `GET /api/jobs/{job_id}/events` (SSE)
- `POST /api/jobs/{job_id}/cancel`
- `POST /api/jobs/{job_id}/repeat`
- `GET /api/tasks?summary=` (unified generation jobs and workflow runs; `summary` omits the full graph)
- `GET /api/tasks/{task_id}/graph` (graph snapshot of a workflow run)
- `POST /api/tasks/{task_id}/repeat` (repeats a finished workflow run)
- `GET /api/media?kind=&q=&sort=&limit=50&offset=0` (indexes the WanGP output roots)
- `GET /api/media/roots?force=` (scan stats and the roots being indexed; `force=true` requests a full rescan)
- `GET /api/media/{media_id}` (file facts and embedded metadata; Worlds add a manifest summary)
- `GET /api/media/{media_id}/thumbnail` (JPEG from the shared Deepy thumbnail engine)
- `GET /api/media/{media_id}/file` (streams the original file for previews and downloads)
- `POST /api/media/upload` (multipart `file`; copies into the matching WanGP output root)
- `DELETE /api/media/{media_id}?confirm=true` (removes the file and its .json sidecar)
- `POST /api/media/{media_id}/sendto` with `{"plugin", "slot"}` (parks a one-shot hand-off and returns a `/?studio_sendto=` URL; see above)
- `GET /api/sendto/targets` (SendTo-capable plugins from their `sendto.json` manifests, plus bridge availability)
- `GET /api/sendto/{handoff_id}` (hand-off status: pending / consumed / expired)
- `GET /api/graph/status` | `/catalog` | `/templates`
- `GET /api/graph/workflows` | `POST /api/graph/workflows` | `GET /api/graph/workflows/{slug}` | `PUT /api/graph/workflows/{slug}` | `DELETE /api/graph/workflows/{slug}`
- `GET /api/graph/workflows/{slug}/export?format=studio|comfyui`
- `POST /api/graph/import` | `/validate` | `/blocks` (`DELETE /blocks/{block_id}`; `interface` field saves a macro recipe)
- `POST /api/graph/subgraphs/collapse` (`{graph, selected_ids, name?}` → one macro node) | `POST /api/graph/subgraphs/expand` (`{graph}` → flattened v1 IR)
- `POST /api/graph/runs` with `{graph, inputs, reuse_cached?, up_to?}`; `GET /api/graph/runs/{run_id}`; `GET /api/graph/runs/{run_id}/events` (SSE); `POST /api/graph/runs/{run_id}/cancel`, `/repeat` and `/retry` (`{graph?, inputs?, reuse_cached?}`)
- `POST /api/graph/cache/check` with `{graph}` (per node: content hash, whether it randomizes, and whether a run with reuse on would take its output from an earlier run)
- `GET /api/environment` (capability registry: plugin states, integration levels, licenses)
- `GET /api/licenses` (license texts shown in Settings)
- `GET /api/telemetry` (CPU, RAM and GPU snapshot)
- `GET /api/plugins/health[?wait=1]` (installed-vs-upstream state per plugin: version, fork/divergence flags, local commits, remote reachability; `wait=1` also contacts remotes once)
- `POST /api/plugins/health/refresh` (background upstream scan, cooldown-limited)
- `GET /api/plugins/health/history` (recent scan history)

The former `/studio/api/workflow/*` routes and the `/studio/legacy/` pages are removed (404). In this fork `/studio` is not served by Cockpit at all.

## Workflow editor and engine

The Workflow view is a React Flow editor (`@xyflow/react`) backed by Cockpit's own graph engine in `graph/` and the
`/api/graph/*` routes. It does not require `wan2gp-wanflow-ui` and vendors no external canvas code. Graphs use
the Studio IR (`wan2gp-studio-graph` v1) stored in `<workspaces>/studio/graphs/`, with user blocks in `<workspaces>/studio/blocks/`
and runs persisted in `<workspaces>/studio/studio_runs.json` (`engine: "studio-native"`). ComfyUI JSON import/export is
built in; old WanFlow-era JSON is normalized on import by the IR layer.

**Step memoization** (`graph/cache.py`, `graph/scope.py`). Every node gets a content hash: node type, enabled flag, its
params in the form the executor uses them (the WanGP task settings of a generation node, the processor and parameters
`resolve_postprocess` derives for a `postprocess` node, so a legacy `lanczos2` and `lanczos` × 2 hash alike) and the hashes
of the nodes it depends on — edge sources in a stable order per port, plus the node declaring a variable its params
reference. Completed node outputs are kept in run state (`node_outputs`, persisted with the history) and, with "Reuse cached
outputs" on, a node whose hash matches takes its earlier output instead of running, provided the exact input values are
unchanged too (files are tracked by path, size and modification time). Nodes with a random seed always run, and so does
everything they feed. **Retry from failed node** continues a failed or cancelled run with the outputs it completed, and
**Run up to this node** validates and executes the node and its dependencies only. Outputs of ffmpeg nodes are named after
the node's content hash (`<node>_<hash>_trim.mp4`) and published atomically, so runs never replace each other's files.

## Testing

Run the suites with the repo venv:

- `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests -q` (`test_graph_cache.py` and `test_graph_resume.py` cover content hashing, output reuse, retry and run-up-to-node)
- `python -m playwright install chromium && python -m pytest plugins/wan2gp_studio/e2e -q` (SPA browser E2E: a real uvicorn server + headless Chromium covering Generate, Workflow, Queue/Media, Pose & Camera, system views, SSE cutover/resume and memory budgets).
- `python plugins/wan2gp_studio/scripts/gpu_acceptance.py` — end-to-end GPU acceptance against the live API (defaults: `flux2_klein_4b` and `flux2_klein_base_4b`, 4 steps): run 1 cancels mid-denoise, runs 2–3 switch models back and forth, VRAM must return to the baseline; non-zero exit code on any failed checkpoint. Last verified PASS on RTX 5070 Ti Laptop 12 GB with VRAM drift <= 0.02 GiB.
- `cd plugins/wan2gp_studio/frontend && npm test` (Vitest) and `npm run typecheck`.

- The core test run installs pinned test dependencies, including `diffusers==0.36.0` — `shared.utils` imports it at package init, so a missing diffusers fails at collection.
- The Python and browser suites mount the app at `/cockpit`, the same path `setup_ui()` registers.

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — backend, frontend, contracts, bridges and limits; the release blocks at the top and §11–§15 are current, the body below is the archived 1.8 description.
- [User guide](docs/USER_GUIDE.md) — install/upgrade, every section, gallery, workflow, resources.
- [Integration and compatibility](docs/INTEGRATION.md) — L1/L2/L3 matrix, capability registry, degradation rules.
- [Troubleshooting](docs/TROUBLESHOOTING.md) — 404/401/503/422, NVML, empty gallery, known issues.
- [Prompt Engineer node](docs/PROMPT_ENGINEER.md) — deferred node type; kept for the intended behaviour.
- `docs/STUDIO_PARAMETER_SCHEMA.md` and `docs/STUDIO_17_UI_REPORT.md` — audits of the 1.7 parameter inspector and UI increments (historical; file names kept).

## WanGP attribution

WanGP Cockpit is an integration built on WanGP. It does not replace or redistribute the WanGP generation engine. Keep the WanGP attribution and applicable license notices intact.
