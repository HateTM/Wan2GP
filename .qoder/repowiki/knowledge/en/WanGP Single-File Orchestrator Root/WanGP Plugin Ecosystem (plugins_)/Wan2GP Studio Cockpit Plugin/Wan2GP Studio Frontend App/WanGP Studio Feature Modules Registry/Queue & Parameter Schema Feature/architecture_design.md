Two sibling sub-features share the same design philosophy of pure-function stores wired to React components.

`parameters/` — Pure-state layer:
- `schemaCore.ts` declares the canonical `CORE`, groups (`GROUP_ORDER`), `ATTACHMENT_KEY_SET`, and `NON_PARAMETER_KEYS` as build-time defaults.
- `schemaAdapter.ts` merges native `NativeSettingDescriptor`s over `CORE` via `mergeDef`, normalizes types/choices, derives the effective UI control (`effectiveControl`), coerces user input (`coerce` → `CoerceResult`), and provides `valuesEqual` with step-aware numeric epsilon.
- `parameterState.ts` is an immutable store over the raw `settings` object: helpers like `getParameterValue`, `setParameterValue`, `isParameterModified`, `unsupportedKeys`, and `resetAllParameters` always return the exact same reference when nothing changed, and treat `custom_settings` as a nested bucket that survives full reset (preserving unknown/non-schema keys and media attachments).
- `ParameterForm.tsx` renders each field through `effectiveControl`, keeps a local draft for text inputs so external updates never overwrite in-flight typing, and validates via `coerce` before committing.
- `mediaRoles.ts` + tests complete the role classification used by the form; `__tests__/*.test.ts` cover the three layers independently.

`queue/` — Subscription state layer backed by vanilla Zustand:
- `jobsManager.ts` exports `createJobsStore()` returning a global singleton `jobsStore` plus `useJobsStore(selector)` narrow selectors. The store tracks `jobs`, ordered history (capped at 30), `serverActiveCount`, and toast notifications with pausable timers.
- `createJobSubscriptionManager(deps)` opens one SSE stream per job via `connectSse(jobEventsPath(jobId))`, dispatches envelope kinds `queued`/`progress`/`status`/`error`/`complete` into store patches, emits toasts on terminal states, falls back to a final HTTP snapshot when a stream ends without `complete`, and reconnects gracefully.
- `QueueView.tsx` polls `/api/tasks` and syncs `serverActiveCount`, filters tasks, and reuses `JobMonitor`; `JobMiniCard` inside `JobMonitor` calls `cancelJob` and exposes cancel confirmation through `ConfirmDialog`.

Cross-feature boundaries: both modules import from `../../api/*` (`sse`, `jobs`, `types`) but do not depend on each other; `QueueView` additionally imports the shared `jobsStore` instance directly rather than going through hooks.