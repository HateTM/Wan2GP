# WanGP Studio — User Guide

WanGP Studio is the lightweight web workspace bundled with this fork as the `plugins/wan2gp_studio` plugin. It drives the **already running** WanGP runtime: one process, one model loader, one native queue. Studio never starts a second runtime and never loads models by itself.

## Requirements

- WanGP **18.84 or newer** (the plugin declares `wan2gp_version: 18.84`).
- A working WanGP installation with at least one model available locally.
- Optional plugins (see `INTEGRATION.md`) — Studio works without them and shows their state instead.

## Install and upgrade

1. The plugin lives in `plugins/wan2gp_studio`. Enable it in the WanGP **Plugin Manager** (or add `wan2gp_studio` to `enabled_plugins` in `wgp_config.json`).
2. Restart WanGP. Startup log should contain `Loaded App: WanGP Studio (from wan2gp_studio)`.
3. Open `http://<host>:<port>/studio/`.

Upgrade: pull the branch, restart WanGP, reload the page. Studio keeps no database; the only state is `workflow` JSON files inside the plugin folder.

Uninstall: disable the plugin in the Plugin Manager and restart. Generated media and workflows stay on disk.

## Views

| View | Purpose |
|---|---|
| **Dashboard** | Runtime, library and activity overview; quick jumps to other views |
| **Workflow** | Model library + real node canvas (WanFlow UI) + inspector; quick generation and saved workflows |
| **Gallery** | Media Center: images, videos, audio, Worlds; search, filters, sort, lightbox, upload, delete |
| **Resources** | Read-only GPU / RAM / CPU / process telemetry and Studio activity |
| **Settings** | Read-only diagnostics: plugin states, integration levels, licenses, media roots |

Deep links: `#dashboard`, `#workflow`, `#gallery`, `#resources`, `#settings`.

All sections share one top navigation bar. On the right of that bar: the WanGP runtime state, a GPU chip that opens the **System resources** popover (GPU, VRAM, RAM, CPU, temperature, power, fan — read-only, straight from WanGP telemetry), **?** for the keyboard help, and the model-catalog refresh. The popover never moves the workspace: it closes on `Esc`, on ✕, on an outside click or by pressing the chip again.

The generation and workflow screens keep the native **Queue** at the bottom as compact rows (thumbnail, model, state and stage, progress, actions). The very bottom strip is the **Media centre**: collapsed by default, it expands into a filmstrip of recent results and opens any item in the Media Center lightbox.

The **Queue** view is the full history: every row says what the task is doing (a generation shows its phase, a workflow run shows the node it is executing), how far it is, and why it failed. **All / Active / Completed / Failed** filter the list, and the summary line counts each state. A cancellation shows as **Cancelling…** until the native queue actually stops.

## Generate

1. Pick a model in the **Models** panel (green dot = model files available locally; grey = missing, downloading happens on first run).
2. Work in three panes: the model list on the left, the **preview** in the centre and the parameters on the right.
   - The preview plays the newest results of this Studio: **All / Video / Image / Audio / World** tabs, a stage with native video or audio controls, a facts line and a filmstrip. Clicking a frame selects it; a World opens in the native Worlds gallery. With no results yet it says so instead of showing an empty box.
   - The inspector is built from the selected model: it only shows settings that model declares, with the ranges, steps and choices WanGP reports. A parameter whose value equals the model default has no badge; once changed it is marked **Modified** and gets its own **Reset**. **Reset section** and **Reset all to model defaults** reset a group or the whole form.
   - **Advanced JSON** stays available at the bottom of the inspector and always holds the complete native settings object. Edit it or edit the controls above — the two stay in sync, and invalid JSON is reported inline instead of being applied.
   - Keys that Studio does not recognise are never dropped: they are listed under the JSON editor and survive edits, resets and model switches.
   - **Input media** slots name what they expect (image / video / audio) and the native WanGP key they fill. A slot shows *No file selected* until something is attached, then the file name, its size and a thumbnail. The wrong kind of file is refused with an explanation instead of being uploaded, and **✕** removes an attachment without touching the rest of the form.
3. Switching models keeps every compatible value. When the new model does not declare one of your settings, a notice names it and offers to remove it — nothing is deleted on its own.
   - Loading a preset applies only the parameters that preset actually changes, lists them in the notice, and offers **Restore previous**; your other edits stay as they were.
4. Press **Run generation**. Studio opens **Queue**, where you can follow progress or cancel the task.
5. Open the task's results directly in **Media Center**. For a task with several results, use the selector in the preview.

## Gallery

- Filters: All / Images / Videos / Audio / Worlds / 3D; search matches file names and prompt hints; six sort modes.
- Cards are virtualized: only the visible window is rendered, thumbnails are produced on demand by WanGP's own thumbnail engine.
- Lightbox: preview, facts (type, size, dimensions, duration, seed, model, date), prompt with **Copy**, **Use settings** (loads the generation parameters back into the inspector), **Send to plugin** (real SendTo, see below), **Copy path**, **Download**, **Delete**.
- **Select** mode enables multi-select and bulk delete. Deletion is permanent and also removes the `.json` sidecar when present.
- **Upload** (button or drag & drop) copies images/videos/audio into the matching WanGP output root, sanitizes names and never overwrites existing files.
- Worlds (`.wgpworld`) are shown with their poster and manifest facts; exploration stays in the native Worlds gallery.

## Send to plugin (SendTo)

If an installed plugin ships a `sendto.json` manifest (Image Suite does: *Img2Img*, *MultiCanvas*, *Modify*), the lightbox shows a **Send to plugin** row. Pick a slot, press **Send**, and Studio opens the WanGP UI with a one-shot hand-off: the frame lands in that plugin's inbox and its tab is selected, so the image is already loaded in the chosen slot — no clipboard pasting.

- The hand-off is one-shot and expires after two minutes; send again if the tab sat idle.
- Popups must be allowed for the WanGP origin; if the browser blocks the tab, Studio shows the URL to open.
- Without a SendTo-capable plugin the row shows "No SendTo target" and **Copy path** stays as the manual fallback.

## Workflow

- The canvas is the WanFlow UI editor served through Studio (`web/assets/canvas.*`, Apache-2.0, see attribution).
- **Save** and **Ctrl+S** store the current graph as `wan2gp-wanflow-ui` JSON in the plugin's `workflows/` folder. **Save as…** creates a separate graph, even when another graph has the same name. Use the selector to reopen it.
- **Run** submits the graph to the native queue through Studio's facade; node states update over SSE; **Cancel** requests cancellation at the next node check.
- The bottom panel shows active Studio tasks. **Open Queue** shows the history, where you can open or repeat a stored workflow run.
- Reusable blocks: select a group and press *Save as reusable block* in the inspector; saved blocks appear in the canvas palette and can be inserted into other graphs. Deleting a block asks for a second click in the palette.
- Execution requires the optional `wan2gp-wanflow-ui` plugin. Without it the view shows `not_installed` and everything else keeps working.
- Import/export: `GET /studio/api/workflow/workflows/{id}/export` and `POST /studio/api/workflow/import`. Legacy `wan2gp-workflows-v2` (`stages`) files are migrated automatically with a warning. ComfyUI **API** graphs and ComfyUI **UI-format** graphs are imported as opaque `comfyui_node` nodes — layout, values and links preserved — and exported back in the same ComfyUI format. Neither is executable inside WanGP.

### Keyboard

The canvas is fully operable without a mouse:

- **Tab / Shift+Tab** move focus between nodes and ports, and the focus ring is visible.
- **Enter / Space** selects the focused node (hold **Shift** to add it to the selection). On a port it starts a connection (output) or completes it (input) — after starting, focus jumps to the first compatible input port.
- **Arrows** move the selection by 10 px, **Shift+Arrows** by 1 px.
- **Delete** removes the selection and hands focus to the next node.
- **Ctrl+G** groups the selection, **Ctrl+S** saves, **Escape** cancels a connection, closes the inspector drawer or clears the selection.
- Keys are never intercepted while an inspector field has focus, and the palette lists the same shortcuts under *Keyboard*.

## Resources

Values come from the sources WanGP already owns: NVML for GPU facts (utilization, VRAM, temperature, power, fan), psutil for RAM/CPU/process, Studio's own registries for jobs and workflow runs. When a value is unavailable it is shown as `unavailable`, never as zero. The view polls only while it is visible.

## Settings

Read-only diagnostics: the capability registry (plugin states, integration level L1/L2, license), core version and the media roots being indexed. Studio never changes WanGP settings — use the native UI for that.

## Keyboard

- `/` focuses the active search field.
- `Esc` closes the lightbox.
- `Enter` / `Space` on a media card opens the lightbox or toggles selection in Select mode.
