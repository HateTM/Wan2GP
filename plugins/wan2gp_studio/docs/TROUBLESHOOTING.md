# WanGP Cockpit — Troubleshooting

Cockpit is served at `/cockpit/`. Before the 2026-12-26 rename it was called WanGP Studio and lived at `/studio/`; that address now belongs to another plugin. API paths below are relative to `/cockpit`.

## The WanGP Cockpit tab is missing, or `/cockpit/` returns 404

- WanGP is older than 19.0: the tab needs the app navigation the core introduced in v19.
- The plugin is not enabled: check the Plugin Manager (`wan2gp_studio` in `enabled_plugins`).
- WanGP was not restarted after enabling: the web app is mounted at startup.
- The startup log should contain `Loaded App: WanGP Cockpit (from wan2gp_studio)` followed by `WanGP Cockpit App: http://<host>:<port>/cockpit/`.
- An old bookmark to `/studio/` no longer points to Cockpit.
- `/cockpit/` shows the WanGP page with the Cockpit tab instead of the bare app: by design, it is the launch page. The app document itself is `/cockpit/?embedded=1`.

## The tab stays empty, or the browser reports a refused connection

The tab loads `/cockpit/?embedded=1` in a same-origin iframe. A reverse proxy or browser extension that rewrites `X-Frame-Options` / `Content-Security-Policy`, or WanGP served from another origin than the one in the iframe, breaks it. Open `/cockpit/?embedded=1` directly in a tab to see the raw error.

## `/cockpit/` shows "WanGP Cockpit SPA is not built yet" (HTTP 503)

`web/spa/index.html` is missing. Build the SPA once:

```bash
cd plugins/wan2gp_studio/frontend && npm ci && npm run build
```

Then reload the page. The repository already contains the built SPA, so this normally only happens after the folder was cleaned.

## 401 / 403 responses

- `401 {"detail": "Sign in to WanGP."}` — WanGP runs with `--auth`; sign in at `/auth/login`.
- `403` on POST — the request came from another origin. Cockpit relies on WanGP's same-origin check; use the page served from the same host and port.
- `403 Media file is outside the indexed roots.` — the file was moved out of an indexed folder after indexing; refresh the gallery.

## 503 "WanGP web session is not ready"

The routes for models, jobs and graph runs need the running WanGP WebUI session. Wait until the WanGP UI is up; if the error persists, check the WanGP log for startup errors.

## Generate

- `Model catalog error: …` or `Could not load model: …` — the models API failed. Open `/cockpit/api/health` and `/cockpit/api/models` in a browser tab to see the raw error.
- `Select a model to load defaults` — no model is selected yet.
- Submit errors: `settings.model_type is required.` (400), `Unknown model_type: …` (400), `Request must contain a settings object.` (400), `WanGP Cockpit already has 50 queued or running jobs.` (429).
- Cancel answers `Job has not been admitted by WanGP yet.` (409): cancel again once WanGP has accepted the job.
- A wrong file for a slot is refused before upload: `This slot takes {kind} files, but {file} is {kind}.`
- `.avif` is refused before upload (`Unsupported file type: …`): it is not an image type WanGP stores. Use PNG, JPEG, WebP or GIF.
- `This model has no prompt enhancer setting` — the selected model does not declare a prompt enhancer field.
- `This object targets {model_type}; pick that model from the list first.` — the JSON editor refuses a settings object that belongs to another model.
- The **Pose** button is missing — the selected model declares no image input that can take a pose map (see `pose_targets.py`).

## Workflow

- `Validate` lists every problem; each error is clickable and jumps to the node. `Run` validates first and stops with `Graph has N validation error(s)`.
- A wire dropped on incompatible ports, a connection that would close a cycle, or a duplicate edge is refused with `Connection rejected: incompatible port types, cycle or duplicate edge`.
- `Node … type '…' is deferred and not executable in this release` — `ai_analyze`, `prompt_engineer`, `mask_editor`, `magic_mask` and `compare_ab` are listed in the catalog but not implemented yet. Remove the node.
- `Graph preflight failed: …` at run start — an input node has no file path or points to a missing file, or a postprocess node references a missing file.
- `Too many active graph runs (n/3). Cancel one first.` (429) — at most three runs execute at once.
- `Wait for the active graph run to finish before repeating it.` (409).
- `WanGP native prompt enhancer engine is not available in this runtime.` — the Prompt Enhancer node needs WanGP's enhancer engine. Remove the node or enable the enhancer in WanGP.
- Import answers `422 {message, report}` when nothing can be mapped. A partial import shows an import report whose entries name each skipped node and the reason; a ComfyUI graph only yields native nodes for types the engine knows.
- `Save the workflow first to export ComfyUI format` — ComfyUI export works for saved workflows only.
- `Cockpit native graph engine is not initialized.` (503) — the graph engine could not be created at startup; check the WanGP log.

## Queue looks stale or empty

- Queue polls `/api/tasks` every 5 s only while the tab is visible and Queue is open or something is active. Returning to the tab refreshes it immediately.
- After a restart, Queue shows up to 50 finished jobs and runs restored from `<workspaces>/studio/studio_jobs.json` and `studio_runs.json`.
- `No jobs submitted from this browser tab yet. Live progress will stream over SSE here.` in Generate is normal: live cards only track jobs started in this tab.

## Gallery is empty or stale

- Cockpit indexes the four output paths from `wgp_config.json` (`save_path`, `image_save_path`, `audio_save_path`, `mesh_save_path`), dedicated workspace folders and `<workspaces>/studio/graph_outputs`. Only existing folders are indexed; hidden entries and the `_tmp`, `archives` and `__pycache__` folders are skipped. `GET /cockpit/api/media/roots` lists the roots and reports the last scan.
- Scans are incremental: only directories whose mtime changed are re-listed, and a full reconcile runs at least every 60 s. A file overwritten in place stays stale until that full scan. `GET /cockpit/api/media/roots?force=true` forces one.
- `No media matched these filters.` — clear the type filter or the search. Search matches file names and the prompt hint embedded in the file name, not embedded metadata.
- Broken thumbnails: thumbnails come from WanGP's own engine; the API answers 404 `No thumbnail available for this item.` for files it cannot render.
- `.wgpworld` files exist only next to their generated `.mp4` and open in WanGP's Worlds gallery, not inside Cockpit.
- Cockpit has no delete, copy-path or download button in the gallery. Files can be deleted through the API only: `DELETE /cockpit/api/media/{media_id}?confirm=true`.

## Upload rejected

- `Unsupported media type: .ext` (400) — only image, video and audio extensions are accepted; `.avif` is not an image type the server stores. World, 3D and app files are rejected.
- `File is larger than 512 MB` (413), or `… is larger than 512 MiB` in the browser — the limit is `MEDIA_UPLOAD_MAX_BYTES` in `plugin.py` and the same cap on the client.
- `WanGP output folder is not configured.` (500) — the matching output path is missing from `wgp_config.json`.
- `Upload failed (network error)` — the connection dropped; use **Retry** on the row.
- Drag-and-drop is not implemented; use the **Upload files** button.

## Send to plugin does nothing

- The lightbox shows `No compatible SendTo targets for this media type.` — no enabled installed plugin accepts this kind of media through a `sendto.json` manifest. Install Image Suite from the Plugin Manager and restart WanGP.
- After **SendTo** the lightbox shows `Handoff created (<id>).` with the link `Open in WanGP UI (…) →`. A hand-off lives 120 seconds and is consumed once; a stale or used id shows `Send to plugin: this hand-off is no longer pending. Send it again from Cockpit.` Send again from the lightbox.
- `Send to plugin: the WanGP bridge is not installed. Restart WanGP after updating Cockpit.` — the hidden bridge control is missing from the main WanGP UI (its anchor is the generation status block). Restart WanGP after enabling or updating the plugin; the console prints `[Cockpit] SendTo bridge …` when the anchor was not found.
- `Send to plugin: WanGP did not accept the frame. Retry from Cockpit.` — the target inbox did not confirm delivery in time.
- The target tab did not open — the toast still names the destination: `Sent to <plugin · slot> — switch to that tab to load the frame.` Select that tab by hand so the plugin drains its inbox.
- API answers: 409 `Plugin '<id>' is not installed or does not accept sends.`, 409 `<label> is disabled in the WanGP Plugin Manager.`, 400 `Slot '<slot>' is not offered by <label>.`, 400 `<label> accepts <list> - not <kind>.`, 404 `The media file no longer exists.`

## Resources shows `unavailable`

- GPU card: NVML is unavailable (`pynvml` missing, driver without NVML, or a non-NVIDIA GPU). Cockpit reports the source honestly instead of zeros.
- `fan —` on laptops is normal: many mobile GPUs expose no fan reading.
- CPU may show `0.0%` on the very first sample; psutil needs one interval between reads.

## Plugins shows an odd state badge

The table is a diagnosis, not an updater: Cockpit never changes plugin code. States mean: `built-in` (not a git checkout), `no-remote`, `no-upstream-ref` (no origin branch found), `unreachable`, `stale-refs` (fetch failed, counted from old refs), `upstream-gone`, `fork-detached`, `fork-unavailable`, `fork-diverged`, `fork` (ahead only), `behind` (behind only), `current`. A remote check runs only after **Проверить обновления**, at most once per 120 s.

## Jobs SSE replays history

By design: Cockpit streams from a cursor (`?cursor=` or `Last-Event-ID`) and keeps bounded histories (jobs: 100 events per job; workflow runs: 400). Pass the last event id to resume; a fresh connection without a cursor replays the bounded buffer and then ends.

## Known third-party issue: krea2 plugin error on startup

`[PluginManager] ERROR in post_ui_setup for wan2gp-krea2-identity-edit` comes from that plugin (`custom_settings_visibility_trigger` missing). WanGP isolates plugin failures; Cockpit is unaffected. Report upstream or disable the plugin.

## Nothing leaves the machine

Cockpit makes no outbound network calls. It reads local files, talks to the local WanGP runtime and renders local media. Uploads write into the configured output folders. The only exception is Plugin Health on request: **Проверить обновления** runs `git fetch` against the remotes configured in the plugin folders.
