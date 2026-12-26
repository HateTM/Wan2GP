# Studio 1.7 — visual system and shell rework (ST17-17)

> **Historical document.** It describes the vanilla 1.7 shell of the plugin when it was called WanGP Studio. The plugin was renamed WanGP Cockpit on 2026-12-26, and in 2.0.0 the vanilla frontend was replaced by the React SPA (`frontend/`, built into `web/spa/`). The file names below (`web/index.html`, `web/assets/studio.css`, `studio.js`, …) refer to the removed legacy files.

Status: first delivery. The shell, the tokens and the two floating surfaces are
done and covered by tests. The large preview area from the reference is the next
increment (see *Not done yet*).

## 1. Design tokens

`web/assets/studio.css` ends with a token block; every rule added in 1.7 reads
from it, so a section cannot drift from the system again.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#0b0e14` | window background (with a soft radial highlight) |
| `--panel` | `#121722` | primary surface |
| `--panel-2/3` | `#161c29` / `#1b2231` | raised surfaces, hover |
| `--line` / `--line-soft` | `#242c3c` / `#1a2130` | borders, separators |
| `--text` / `--muted` | `#e9eef8` / `#93a0b6` | primary and secondary text |
| `--accent` | `#7c5cff` | primary actions, active nav, progress |
| `--accent-2` | `#5b8cff` | secondary accent |
| `--accent-soft` | `#241f45` | active/selected background |
| `--green` / `--amber` / `--red` | `#3fcf9b` / `#e0a95f` / `#ef6f7a` | success / warning / error |
| `--radius`, `--radius-sm` | `10px`, `7px` | panels / controls |
| `--shadow-1/2` | `0 6px 18px`, `0 16px 40px` | popovers, floating panels |

Typography tokens (`--font-screen` … `--font-code`) come from the ST17-10 layer
and stay in force: 22 px screen titles, 14 px panel titles, 12 px labels,
10.5 px metadata, 12 px JSON.

## 2. Shell

- **One top bar.** The left sidebar is now a horizontal navigation strip:
  brand, the seven sections, and the right-hand cluster (runtime state, GPU chip,
  help, refresh, version). `display:contents` on the nav groups flattens them so
  the markup stays untouched and every `id` keeps working.
- **Context bar.** Breadcrumb on the left, runtime pill and controls on the
  right, 46 px tall.
- **Queue rows.** The drawer is now a compact list across the full width:
  thumbnail, kind badge, model, state (with stage), progress bar with percent,
  and the actions (results, repeat, cancel). Failures show the reason in red with
  the full text in `title`.
- **Media dock.** A collapsed strip at the very bottom ("Media centre"). It loads
  a 24-item window on first expand, shows a filmstrip, opens items in the Gallery
  lightbox, and has an *Open Media Center* action. No polling.
- **System popover.** The GPU chip opens a floating panel with GPU / VRAM / RAM /
  CPU / thermals from `GET /api/telemetry`. It never reflows the workspace,
  closes on Escape, on the close button, on an outside click or by pressing the
  chip again, and shows "unavailable" for anything the API does not return.
- **Help popover.** The `?` button lists the canvas keyboard shortcuts.

## 3. Responsive behaviour

Checked at 1920×1080, 1600×900, 1440×900, 1366×768, 1280×720, 1024×768,
768×1024 and 390×844 by `e2e/test_v17_visual.py` (no horizontal overflow, the
primary action inside the viewport, no overlap, inspector reachable):

| Width | Behaviour |
|---|---|
| ≥1440 | three-column workspace, full navigation |
| 1366–1024 | navigation keeps one row; workflow panes fold into drawers; the canvas keeps ≥220 px |
| ≤1024 | workspace panes stack and scroll inside the workspace; the canvas never collapses |
| ≤680 | navigation becomes a scrollable strip, panels stack, the queue and the dock stay reachable |

## 4. Test evidence

| Suite | Covers |
|---|---|
| `tests/test_frontend_static.py` | asset wiring, every JS DOM id exists, syntax |
| `tests/test_parameter_ui.py` | schema/state/renderer unit checks, canvas reuse |
| `e2e/test_v17_shell.py` | single-row navigation, popover open/close/no-reflow, help content, dock expand/collapse, queue visible on Generate |
| `e2e/test_v17_visual.py` | 8 resolutions × 3 views: overflow, primary actions, reachability |
| `e2e/test_v17_queue_feedback.py` | stage and run node, progress semantics, failure reason, cancelling state, queue filters and summary |
| `e2e/test_v17_inspector.py`, `test_v17_workflow_inspector.py`, `test_v17_canvas_keyboard.py` | parameter layer, canvas integration, keyboard |
| `e2e/test_v17_layout_baseline.py` | 8 resolutions × 3 views against a recorded geometry baseline (`e2e/baselines/layout-1.7.json`, ±12 px) |
| `e2e/test_v17_generate_variants.py` | image / audio models: capability-specific controls, model switch, edits surviving a view switch |
| `e2e/test_v17_media_slots.py` | media slots: wrong-kind rejection, preview + name + size, clearing drops the key |

Screenshots for the release review: run the visual suite with
`STUDIO_VISUAL_DIR=_visual`; it writes `gallery|generate|workflow-<WxH>.png` for
all eight resolutions. No binary baselines are committed.

Geometry baselines **are** committed, because they diff readably:
`e2e/baselines/layout-1.7.json` records pane widths and heights for every
resolution and view. Re-record it after an intentional layout change with
`$env:STUDIO_BASELINE = "write"` and rerun `test_v17_layout_baseline.py`; a normal
run fails when any pane drifts by more than 12 px.

## 5. Deliberately unchanged

- The Workflow canvas keeps its own visual language inside the iframe (it is a
  vendored editor); only its framing, toolbar and focus rings follow the system.
- Notifications are **not** implemented: there is no notification source to show,
  and inventing one would mean fake data.
- Queue ordering, submission and cancellation still go through the native WanGP
  queue — the UI only reads it.

## 6. Not done yet

- Cover art for models: there is no image source for it, so the cards use a colour
  avatar with the model's initial (category-coloured) instead of a fabricated
  thumbnail. Real covers would need an asset per model.
- Plugin-supplied sections (Dashboard, Plugins) inherit the tokens and were checked
  visually, but only their shared components were re-styled.
- Queue pause / reorder actions from the reference are not exposed: the native
  queue has no pause or reorder endpoint, and inventing disabled buttons would be
  worse than omitting them.
- Notifications are not implemented: there is no notification source to show.
- Sending media from the dock straight into Workflow / the editor is still done
  through the Media Center lightbox, not from the strip itself.
- Context menus are not implemented; hints use native `title` attributes.

## 6b. Model cards and the Plugins view

- `model-card` now renders a 22 px colour avatar with the model's initial, aligned
  with a 12 px name and a 10.5 px metadata line (`generate.js`, `models.js`,
  `studio.js` share the markup).
- The Plugins board was dead on arrival: `plugins.js` closed its IIFE before
  `renderHistory`/`loadHistory`, so those ran at top level without `S` and threw
  `ReferenceError` on activation. The module is one IIFE again, and both a static
  test (single IIFE closing) and an e2e test (no page error, history rendered)
  guard it.

## 7. Generation workspace (delivered after the first report)

The generation screen now matches the reference structure: one narrow left column
(model picker, prompts, parameters) and the preview filling everything else,
queue under the workspace and the media dock at the very bottom.

- The two left panels sit flush (no radius at the seam, no row gap) so they read
  as a single card, exactly like the reference: model list on top, `SETTINGS`
  below it, both scrolling inside the column.
- The preview takes the remaining width and the full height of the workspace
  (`1fr`), so it grows whenever the workspace grows.
- Below 1025 px the column stacks in the order preview → model list → parameters,
  keeping the preview as the largest row.

- `web/assets/preview.js` renders the newest results of the running Studio:
  kind tabs (All / Video / Image / Audio / World), a stage that plays video and
  audio in place, a facts line (kind, size, duration, source size, model when the
  index provides it) and a filmstrip of the last 24 items.
- Worlds are not embedded: the stage shows the poster plus a link into the native
  Worlds gallery.
- The panel loads one page on activation and after a submission; it does not poll.
- Parameters moved above presets/attachments/JSON in the right column so the
  schema-driven controls are visible right below the prompt.
- Below 1025 px the three panes stack with bounded rows and internal scrolling,
  so **Run** and the queue stay inside the viewport (verified by the visual suite).

## 12. Parameter states (ST17-03)

The renderer and the state store speak the same vocabulary, and every state is a
**text badge**, never colour alone:

| State | Where it appears | How it is shown |
|---|---|---|
| `default` | everywhere | nothing (the field is simply not marked) |
| `modified` | Generate, canvas native block | "Modified" badge + per-field Reset |
| `inherited` | canvas: a value coming from a connected node | "From node" badge, Reset hidden, control disabled |
| `unsupported` | after a model switch | "Not supported" badge; the preserved key is listed in the notice, never deleted |
| _unknown_ | never rendered | kept in the settings object and reported under the JSON editor |

`parameter-state.js` exposes `stateOf(key, {inherited, unsupported})`, which returns
`default` / `modified` / `inherited` / `unsupported`; `unsupported` and `inherited`
take precedence over `modified`, because the local value is only a fallback there.
Unit checks in `tests/test_parameter_ui.py` cover the precedence and the badge markup.

## 13. Media inputs (ST17-08)

`web/assets/media-picker.js` is the single place that decides what a slot accepts:
MIME first, extension as the fallback (some pickers hand over an empty type, and
`.gif` is legitimately either kind). Generate's role slots and the advanced
attachment picker both upload through it, so the rules cannot drift apart.

- A slot names its role and the native attachment key, shows **No file selected**
  when empty, and **name · size** with a thumbnail once filled.
- A file of the wrong kind is rejected with a sentence that names both kinds; the
  settings object is not touched.
- Replace and ✕ are explicit actions; clearing removes the attachment key and the
  preview.
- Thumbnails come from the media index by id (`/api/media/<id>/thumbnail`), which
  the upload response provides. Values that predate the session (a preset path)
  fall back to a kind glyph instead of inventing a preview.
## 13. Left column parity with the reference (model card, prompt card, parameter grid)

Delivered: the Generate column now follows the reference mockup one block at a time.

- **Model card + dropdown.** `#generate-model-card` shows avatar, name, output-kind badge,
  `model_type` and a caret; it opens `#generate-model-pop`, which hosts the search box,
  the kind filters and the full model list. The popover closes on pick, outside click and
  Escape; the card falls back to `state.detail.model` when the filtered list is empty, so
  it never shows “Pick a model” while a model is selected.
- **Prompt card.** Label with the required marker, gear (scrolls to and focuses the
  `prompt_enhancer` control when the model declares one) and copy button, a borderless
  textarea and a `N / 2000` counter (the schema maximum when the model declares one).
- **Negative prompt** is a collapsed `<details>` row with a character count; it opens by
  itself when the model’s defaults carry a negative prompt.
- **Parameters card.** Its header carries the Settings preset picker and the load action
  (the old separate PRESETS section is gone). Inside, the schema sections render as a
  compact two-column grid with per-field glyphs (`▭` resolution, `⏱` duration/frames,
  `⏲` fps, `∑` steps, `⇄` CFG, `⚄` seed, `⧉` batch, `✦` prompt enhancer). Two columns,
  not the reference’s three: real WanGP labels (“Masking Strength (the Lower the More
  Freedom for Unmasked Area)”) wrap to four lines in a ~105 px cell, the reference only
  had short labels. Section hints are hidden here; every description stays in the
  advanced JSON.
- **Split run button.** Primary Run plus a caret menu with real actions only: run,
  reset to model defaults, open the queue.
- The in-panel `WORKSPACE / Generate` heading is hidden on this view: the breadcrumb
  already carries it and the freed height goes to the parameter column (the settings
  viewport grew from 290 px to 358 px at 1600×900).

Test evidence: `tests/` + `e2e/test_v17_shell.py`, `test_v17_generate_variants.py`,
`test_v17_preview.py` — 164 passed, 2 skipped. The geometry baseline was re-recorded
(`STUDIO_BASELINE=write`) and `test_v17_layout_baseline.py` + `test_v17_visual.py` pass
(8 + 8).
