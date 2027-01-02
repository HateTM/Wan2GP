## System Overview

WanGP is a Python monorepo (entrypoint `wgp.py`) whose own source code does not define a single top-level custom exception hierarchy. Instead, error handling is a **local convention in each module**, with one cross-cutting piece: `shared/deepy/errors.py` exposes a small sentinel-exception family plus an `error_payload()` helper used by the Deepy Gradio/HTTP layer to translate exceptions into UI messages.

## Key files and packages

- `shared/deepy/errors.py` — only ~19 lines. Defines:
  - `DeepyBusy(ValueError)` — sentinel meaning "the requested action cannot run yet"; surfaced as an *info* toast rather than an error.
  - `error_payload(error)` — normalizes any raised object into a dict consumable by the Gradio event/APIs:
    - `DeepyBusy` or `FormConflict` → `{message, title='Info', duration=5, visible=True, level='info'}`
    - Gradio `Error` instances → unwraps nested `.message` chains, preserves `title`/`duration`/`visible`
    - anything else → `{message, title='Error', duration=10, visible=True}`

- `shared/utils/form_sync.py` — defines `FormConflict(ValueError)`, raised by `SharedForm.submit()` when a concurrent form save would overwrite another window's changes. This is one of the few places where `ValueError` is used to model business conflicts (same style appears elsewhere: `CatalogError(ValueError)`, `SceneExportError(ValueError)`, `GraphImportError(ValueError)`, `InferenceProfileError(ValueError)`, `TaggedTextContractError(ValueError)`, `Drama3PromptTooLongError(ValueError)`, `AbcRebuildError(ValueError)`, `ChordSymbolError(AbcRebuildError)`, etc.).

- `shared/deepy/service.py` central consumer/import site. It imports `DeepyBusy, error_payload` and uses them consistently:
  - `publish_error(error)` calls `self.publish('error', error_payload(error))` to broadcast via SSE to the UI.
  - `_run_worker` wraps tasks in `try/except Exception` → `traceback.print_exc(); self.publish_error(exc)`. This is the primary re-raise-up-to-UI boundary.
  - `_submission_slot` and `require_restored` raise `DeepyBusy(...)` for throttling / waiting scenarios instead of returning False or using return codes.

- `shared/deepy/gradio_ui.py`, `hybrid_ui.py`, `server.py`, `workspaces.py` also import from `shared.deepy.errors`, applying the same conversion at HTTP/SSE boundaries.

- Domain modules each own their own exception classes under their own package:
  - `mmgp/offload.py`: `_PinningMemoryError(RuntimeError)`
  - `installation/state.py`: `InstallError(RuntimeError)`
  - `installation/catalog.py`: `CatalogError(ValueError)`
  - `plugins/wan2gp_studio/graph/runner.py`: `GraphRunLimitError`, `GraphRunConflictError`, `GraphSessionUnavailableError` (all `RuntimeError`)
  - `shared/deepy/engine.py`: private `_CompactionCapacityError`, `_CompactionToolCallError`, `_CompactionEmptySummaryError`
  - `shared/deepy/session_store.py`: `SessionStoreError(RuntimeError)` and `SessionLockedError(SessionStoreError)` (the clearest example of explicit inheritance in the repo)
  - `shared/deepy/scheduler.py`: `JobError(ValueError)`
  - `shared/utils/download.py`: `DownloadError(Exception)`
  - `postprocessing/chunking.py`: `FramePlanningError(RuntimeError)` with subclass `ChunkSizeBelowMinimumError`
  - Many others scattered in `models/`, `plugins/`, `shared/`.

## Architecture and conventions

1. **Sentinel-value exceptions over return codes.** The most distinctive pattern is raising `DeepyBusy` (a `ValueError`) to signal a *transient/wait* condition that should NOT be presented as an error. `error_payload` treats it specially as `level='info'` with `title='Info'`. This replaces patterns like `return None` / boolean flags in hot paths (`_run_worker`, `submit`, `require_restored`).

2. **Exception hierarchy is local to the module.** There is no shared base class such as `WanGPError`. Modules use plain built-ins (`Exception`, `ValueError`, `RuntimeError`, `PermissionError`) — sometimes with a descriptive name. A few cases build a tiny subtree (`SessionStoreError`/`SessionLockedError`, `FramePlanningError`/`ChunkSizeBelowMinimumError`, `AbcRebuildError`/`BeatGridError`/`ChordSymbolError`/`MelodyVoiceError`, the Flax `FlaxError` vendor tree). These remain confined to their module.

3. **The only cross-cutting translation surface is `error_payload`.** Everyplace that needs to turn an exception into a Gradio notification goes through `shared/deepy/errors.error_payload`, which guarantees a uniform JSON shape sent over SSE/chat events.

4. **Worker-style execution catches broadly.** `service._run_worker` has the pattern `try: task(); except Exception as exc: traceback.print_exc(); self.publish_error(exc)`, so unhandled exceptions bubble out of async worker threads into the shared UI channel. Other call sites follow the same idea (e.g. `shared/api_webui.py`, `shared/api.py` wrap requests).

5. **No global panic/recover.** Python has no `panic`; recovery is via `try/except` and `contextlib`. No `__main__.py`-level try/catch wrapping the whole process exists beyond per-request/per-task boundaries. Process-lifetime failures (installer, Docker entrypoint) are handled outside Python logic.

6. **Domain errors are raised, not swallowed.** For example, `FormConflict` is raised from `SharedForm.submit` and propagated upward until `error_payload` converts it; middleware layers do not catch it silently.

## Rules enforced by the implementation

- Errors intended for the Gradio UI must be wrapped/translated through `error_payload` before publishing on an event channel, as demonstrated in every `publish_error` call site and `_run_worker` handler.
- Transient “wait” conditions use `DeepyBusy` (subclass of `ValueError`) so that `error_payload` renders them as `level='info'` info toasts rather than error banners — this is enforced by the `isinstance(error, (DeepyBusy, FormConflict))` check inside `error_payload`.
- `FormConflict` is always paired with `DeepyBusy` semantics and is raised only by `SharedForm.submit` when concurrent edits conflict or the conversation scope changed; callers treat these as user-action hints, not fatal errors.