# WanGP Cockpit — User Guide

WanGP Cockpit (called WanGP Studio until 2026-12-26) is the full-screen web workspace bundled with this fork as the `plugins/wan2gp_studio` plugin. It is served at `/cockpit/` and drives the **already running** WanGP runtime: one process, one model loader, one native queue. Cockpit never starts a second runtime and never loads models by itself.

## Requirements

- WanGP **19.0 or newer** (the plugin declares `wan2gp_version: 19.0`): the embedded tab needs the core's app navigation.
- A working WanGP installation with at least one model available locally.
- Optional plugins (see `INTEGRATION.md`); Cockpit works without them and shows their state instead.

## Install and upgrade

1. The plugin lives in `plugins/wan2gp_studio`. Enable **WanGP Cockpit** in the WanGP **Plugin Manager** (or add `wan2gp_studio` to `enabled_plugins` in `wgp_config.json`).
2. Restart WanGP. The startup log prints `Loaded App: WanGP Cockpit (from wan2gp_studio)` followed by `WanGP Cockpit App: http://<host>:<port>/cockpit/`.
3. Open the **WanGP Cockpit** tab in the WanGP UI, or go to `http://<host>:<port>/cockpit/`, which opens that tab in full screen. Before the rename the address was `/studio/`; old bookmarks must be updated.

Upgrade: pull the branch, restart WanGP, reload the page. Saved graphs, blocks and the job and run history live in `<workspaces>/studio/` and survive upgrades.

Uninstall: disable the plugin in the Plugin Manager and restart. Generated media and saved graphs stay on disk.

## The workspace

| Section | Hash | Purpose |
|---|---|---|
| **Dashboard** | `#/dashboard` | Runtime, model, GPU and plugin overview, active tasks, latest outputs |
| **Generate** | `#/generate` | Submit one generation to the WanGP queue without building a graph |
| **Workflow** | `#/workflow` | Node editor over Cockpit's native graph engine |
| **Scene Studio** | `#/scene-studio` | Native 18+ H3 Ref2Vid storyboard and prompt builder with Send to Generate |
| **Media Center** | `#/gallery` | Gallery of WanGP outputs with search, filters, upload and SendTo |
| **Queue** | `#/queue` | Unified list of generation jobs and workflow runs |
| **Models** | `#/models` | Model catalogue with file availability, presets and LoRA inventory |
| **Resource Center** | `#/resources` | Live CPU / RAM / VRAM / GPU telemetry |
| **Plugins** | `#/plugins` | Plugin Health: installed-vs-upstream state of every plugin |
| **Settings** | `#/settings` | Versions, API base URL, integration registry, license texts |

- The **top bar** holds the brand link (to Dashboard) and the ten sections in this order. An unknown `#/…` address opens the Dashboard.
- The **context bar** shows the breadcrumb and three chips. **Jobs N** opens a popover with the latest jobs started in this tab and a link **Open Queue →**. The runtime pill shows `WanGP · session ready|lazy · v2.1.0` (checked every 30 s). The GPU chip shows `GPU 42% · VRAM 35%` (every 15 s); clicking it opens the system popover with CPU, RAM, GPU and VRAM / temperature sparklines.
- The **media dock** at the bottom (`Media dock · last 24`, ▸ expand) lists the newest 24 files on every section.
- Cockpit is embedded in its WanGP tab. Links that leave it (the WanGP UI, SendTo hand-offs, Worlds) open a new browser tab.
- All polling stops while the browser tab or the WanGP tab holding Cockpit is hidden, and resumes when it is visible again.
- Notices appear as toasts for 6.5 seconds; at most five are shown.

## Dashboard

Cards: **Runtime status**, **Models by output** (available / total per kind), **GPU snapshot**, **Environment / plugins**, **Active tasks** (polled every 5 s) and **Latest outputs** (the 8 newest files, each opening the file in a new tab).

## Generate

The screen has three columns. Left: the model picker, the Run card, **Prompt**, **Presets & profiles** and **Media inputs**. Middle: **Parameters** and **Advanced JSON (full settings)**. Right: **Queue monitor** and the preview panel.

1. **Pick a model.** The picker card opens a searchable list (`Search model name, id or family…`) with the chips `All / Video / Image / Audio / 3D`. The dot marks file status: green *files ready*, amber *partial files*, red *files missing*, grey *files unknown*. The line under the card counts `N/M models with files`. The last choice is remembered by the browser.
2. **Write the prompt.** The counter shows `N / limit`; the limit is a guideline, not a hard cap. The negative prompt is a collapsible section that opens by itself when it has text. **⚙ Enhancer** jumps to the model's prompt enhancer setting, **Copy prompt** copies the text, and H3 Ref2VA models also offer a **Scene Studio** shortcut.
3. **Attach media** in **Media inputs**. Slots are derived from the model: *Start frame*, *End frame*, *Image guide*, *Reference images*, *Mask image*, *Guide video*, *Guide audio*, plus any attachment the model already has. **Pick** (or **Add** / **Replace**) uploads a file; **Gallery** picks one from the Media Center; **✕** clears the slot. Only *Reference images* takes several files (up to 32 per pick). Images, videos and audio up to 512 MiB are accepted; a file of the wrong kind is refused with an explanation. If the model has no media inputs, the card says so and still offers an additional attachment row.
4. **Set parameters.** The form is built from the selected model in the groups *Generation*, *Motion*, *Sampling*, *Inputs & conditioning*, *Performance* and *Model options*. A changed value gets a **Modified** badge and its own **Reset**; each group has **Reset group**, the footer has **Reset all to defaults**. Keys the model does not declare are never dropped: they are listed under **Not supported** with a **Remove** button. Switching models keeps compatible values and offers **Drop unsupported** for the rest.
5. **Load a preset** in **Presets & profiles**. Only the parameters the preset changes are applied; the notice lists them and offers **Undo**.
6. **Advanced JSON** always shows the complete settings object, including unknown keys. **Reload**, **Format** and **Apply JSON** (also Ctrl+Enter) edit it; invalid JSON or a settings object for another model is reported and never applied.
7. Press **Run**. The arrow next to it opens a menu with **Submit**, **Reset to defaults** and **Open Queue**. The **Queue monitor** card follows the three latest jobs of this tab with progress, phase, output files and **Cancel**; results appear in the preview panel on the right (tabs `All / Video / Image / Audio / World`, **Refresh**).

## Scene Studio

Scene Studio (`#/scene-studio`) is a native Cockpit view backed by the Cockpit scene engine for MiniMax H3 Ref2Vid storyboards. Build a scene and press **Send to Generate**: Cockpit switches to an available H3 Ref2VA model when one is present and places the generated prompt in Generate's Prompt field. Saved prompts are stored by Cockpit under the active workspaces directory (`studio/scene_studio_saves.json`).

## 3D Pose & Camera

Opens with **Pose** on an image slot or with the **3D Pose & Camera** button, for models that accept a pose map.

- **Тип карты**: `Shaded`, `Pose`, `Depth`, `Silhouette` (reference-image targets allow only shaded, pose and silhouette).
- **Применить как**: the target input of the model, with a note on how WanGP will use the map.
- **Пресеты позы** (`Стойка (нейтральная)`, `T-поза`, `Сидя`, `Шаг`, `Поднятая рука`) and **Сбросить позу**.
- **Камера**: presets (`Фронт`, `Профиль R`, `Профиль L`, `Три четверти`, `Сверху`, `Снизу`, `Крупный план`, `Полный рост`), a `FOV` slider and `Вписать манекен в кадр`. Drag to orbit, scroll to zoom, right-drag to pan.
- **Сустав**: 17 joints with X / Y / Z sliders limited to anatomical ranges.

**Применить** renders a PNG, uploads it into the chosen slot and stores the rig in the settings key `studio_pose_camera`; reopening the window restores the pose, camera and map kind. The 3D view exists only while the window is open.

## Workflow

Three panels: the node palette and library on the left, the canvas in the middle, the inspector and run status on the right.

- **Left panel**: **Add node** (search `Search node types…`), **Reusable blocks** (**Save selection as block**), **Templates** (six built-in starters) and **Saved workflows**.
- **Toolbar**: workflow name, **Save**, **Save copy**, **New**, **Validate**, **Run**, **Cancel**, **Repeat**, **Import JSON**, **Export Studio**, **Export ComfyUI** (saved workflows only).
- **Canvas**: drag between the colored ports to connect; zoom, pan and a minimap are available. A connection is refused when the port types do not match, when it would close a cycle or when it duplicates an edge.

Node types of the native engine:

| Group | Types |
|---|---|
| Input | `input_image`, `input_video`, `input_audio`, `input_mask_image`, `input_mask_video`, `load_media` |
| Generation | `generate_image`, `edit_image`, `inpaint_image`, `generate_video`, `edit_video`, `inpaint_video`, `generate_audio` |
| Config | `resolution_config`, `lora_stack`, `sampling_config`, `attention_config`, `reference_composition` |
| Text | `text`, `prompt`, and the `prompt_enhancer` node |
| Processing | `last_frame`, `extract_frame`, `image_sequence`, `video_probe`, `postprocess`, `ffmpeg_trim`, `ffmpeg_concat`, `ffmpeg_mux_audio`, `ffmpeg_remove_audio`, `ffmpeg_resize`, `ffmpeg_fps` |

- **Inspector**: title and **Enabled** switch for the node, its input ports (a connected port shows **From node** and a **×** to disconnect), a model selector and the parameter form for generation nodes, **3D Pose & Camera** for generation and image input nodes, **File path** with **Choose from Media Center** for input nodes. Other nodes are edited as `params (JSON)` with **Apply JSON** / **Revert**. **Delete node** removes the node.
- **Validation**: **Validate** lists problems; clicking an error selects the node. **Run** validates first.
- **Run status** shows the state of the run, a progress percentage, output files and errors; nodes on the canvas carry `running`, `done`, `error`, `cancelled` or `skipped` badges.
- **Cancel** stops between nodes; files already produced are kept and the run is marked `partial`. **Repeat** starts the same graph again.
- Graphs are saved in `<workspaces>/studio/graphs/`, blocks in `<workspaces>/studio/blocks/`, run outputs in `<workspaces>/studio/graph_outputs/`.
- **Import** accepts Cockpit IR, old WanFlow-era graphs and ComfyUI JSON; the import report lists nodes that could not be mapped. **Export Studio** writes Cockpit IR, **Export ComfyUI** writes ComfyUI's UI format.

Ways into Workflow from other sections: **В Workflow** in the media lightbox, **Use in Workflow** in Models, and **Показать граф в Workflow** on a Queue row.

## Queue

Every row shows a thumbnail, the task name, its kind (`generation` or `workflow`) and engine, the status, a progress bar, the current phase, the start time and the first error. Filters: **All / Active / Completed / Failed**. **Cancel** is offered for active jobs and native runs; **Repeat** for finished ones. The list refreshes every 5 seconds while the tab is visible and Queue is open or something is active.

## Media Center

- **Type filter** `All / Image / Video / Audio / World`, **sort** `Newest first / Oldest first / Name A→Z / Name Z→A / Largest / Smallest`, **search** by file name or the prompt hint in the file name, and **Refresh**.
- The grid is virtualized: only the visible rows are in the browser, so galleries with thousands of files stay fast.
- Tick cards to select up to 1000 files (`Selected N / 1000`, **Clear selection**). The selection is informational; there are no bulk actions.
- Click a card to open the **lightbox**: the file, its size, date, dimensions and duration, the prompt when the file carries one, and **Raw metadata**.
  - **В Generate** attaches the file to a slot (for images, after choosing the **Generate target slot**) and opens Generate.
  - **В Workflow** queues the file for an input node and opens Workflow.
  - **SendTo** hands the file to another plugin (see below).
  - World files open in WanGP's own gallery (**Open WanGP Worlds**).
- Cockpit has no delete, copy-path or download button in the gallery.

## Upload Center

**Upload files** (images, videos, audio, up to 512 MiB each) copies the files into the matching WanGP output folder under a sanitized, never overwriting name. Two files upload at a time; each row shows its progress and can be cancelled, retried or cleared (**Clear finished**). The gallery refreshes once the batch is done. Drag-and-drop is not implemented.

## Send to plugin (SendTo)

If an installed plugin ships a `sendto.json` manifest (Image Suite does), the lightbox shows a **SendTo** row. Choose a target and press **SendTo**: Cockpit parks a one-shot hand-off and shows **Open in WanGP UI (…) →**. That link opens the WanGP UI, where the frame is placed into the chosen slot of the target plugin and its tab is selected.

- The hand-off is consumed once and expires after two minutes; send again if the tab sat idle.
- `No compatible SendTo targets for this media type.` means no enabled plugin accepts this kind of file.

## Models

Search (`Search models by name, id or family…`), **Filter by family**, **Filter by output**, **Only available**, **Refresh**. Selecting a model shows its family, output, file status, resolution choices, number of native parameters, presets and the LoRA files found locally. **Open in Generate** selects the model in Generate; **Use in Workflow** adds a generation node for it. Model files are read-only here; downloading and removal stay in the WanGP Models Manager.

## Resource Center

CPU, RAM, VRAM, GPU load and temperature with sparklines of the last 60 samples, refreshed every 2 seconds while the screen is open. Values come from psutil and NVML; when a source is unavailable the card says `unavailable` instead of showing zeros.

## Plugins

**Plugin health** compares each plugin folder with its upstream: installed and upstream versions, state (`current`, `behind`, `fork`, …), commits ahead and behind, the required WanGP version and compatibility. **Проверить обновления** runs a remote check in the background. Cockpit never updates plugin code.

## Settings

Versions of the WanGP core and of the plugin, the resolved API base URL, links **Open WanGP UI (/)** and **Open Cockpit standalone in new tab**, license texts (**View licenses**) and the integration registry of all plugins with their state, integration level, capabilities and license.

## Keyboard

- `Esc` closes the model list, the Run menu, the media lightbox, the system popover and the 3D Pose & Camera window.
- `Ctrl+Enter` (`Cmd+Enter`) applies the JSON editor.
- `Enter` on a focused gallery card opens the lightbox.
- The model search takes focus as soon as the list opens.

## Where state lives

- `<workspaces>/studio/graphs/` and `<workspaces>/studio/blocks/`: saved workflows and reusable blocks.
- `<workspaces>/studio/studio_jobs.json` and `<workspaces>/studio/studio_runs.json`: the last 50 finished jobs and runs shown in Queue.
- `<workspaces>/studio/graph_outputs/`: files produced by workflow runs.
- `<workspaces>/studio_plugin_health.json`: summary of Plugin Health scans.
- Browser storage: the model selected in Generate.
