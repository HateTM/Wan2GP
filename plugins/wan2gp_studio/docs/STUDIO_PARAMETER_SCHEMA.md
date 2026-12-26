# Studio parameter schema — what WanGP actually exposes (ST17-01)

> **Historical document.** Written for the vanilla 1.7 inspector, when the plugin was called WanGP Studio. The plugin was renamed WanGP Cockpit on 2026-12-26 and its frontend was replaced by the React SPA in 2.0.0. The data sources audited here (`defaults`, `native_settings`, `schema.metadata`, `presets`) still feed the 2.0 parameter form, but the file names mentioned below belong to the removed legacy frontend.

Audit of the parameter surface Studio 1.7 builds its visual inspector on.
Written before any UI work so that the frontend never invents a default, a
range or an enum list that WanGP does not already declare.

Status: verified against `main` at `da29209c` (Studio 1.6.1, WanGP 18.84).
If a source below changes, update this file in the same commit.

## 1. Where the data comes from

| Question | Source | Notes |
|---|---|---|
| Which parameters exist for a model, with defaults | `GET /api/models/{model_type}` → `defaults` | `wgp.get_factory_settings()`: `models/_settings.json` (`primary_settings`), `apply_custom_settings_defaults`, then `settings_version`, `image_mode`, `prompt`, `resolution`, `flow_shift` |
| Which of them are visible, and their labels/ranges | `GET /api/workflow/catalog` → `models[].native_settings` | Built from `shared/extra_settings.iter_defs(model_def, only_visible=True, guidance_phases=1)` |
| Resolution presets | `GET /api/workflow/catalog` → `models[].resolution_choices` | `resolution_api.resolve_resolution_choices`; tiers via `GROUP_THRESHOLDS` |
| Capabilities (outputs, inputs, LoRA, text-only) | catalog → `models[].capabilities` | `wan2gp-wanflow-ui/graph_model.py:model_capabilities` |
| Frame bounds, fps | `/api/models/{type}` → `schema.metadata` | `frames_minimum`, `frames_steps`, `frames_maximum` (video only, via `shared/api.py:_model_frames_maximum`), `fps` |
| Media input roles | `metadata.inputs` (roles) / `capabilities.media_inputs` (per-role detail) | Attachment keys are `wgp.py` `ATTACHMENT_KEYS` |
| Presets / profiles for the model | `/api/models/{type}` → `presets.settings[]`, and `GET /api/models/{type}/settings?setting_id=` | Ids are `accelerator_profile:…`, `preset:…`, `user_settings:…` |
| Installed LoRAs | `/api/models/{type}` → `loras` (`supported`, `loras[]`, `count`) | `wgp.setup_loras` |
| LoRA selection | settings `activated_loras` (list) + `loras_multipliers` (string) | `shared/utils/loras_mutipliers.py`: whitespace/`\|`-separated tokens; tokens per LoRA = phases × branches |

### 1.1 `native_settings` is generated in the WanFlow plugin, not in `shared/`

`grep native_settings` finds it only in JavaScript plus
`plugins/wan2gp-wanflow-ui/node_registry.py:_native_settings`. There is **no**
`shared/` producer and no backend field named `native_settings` in the WanGP
API. The plugin therefore is the contract owner, and it is a vendored fork
guarded by `plugins/wan2gp_studio/tests/test_vendored_sync.py`: editing that
file dirties the fork and must be committed there first.

Shape of one entry: `{key, label, type, min, max, step, choices?, custom?,
disabled?, default?}` where `default` is only filled for `sliding_window_size`.

The builder **removes** five keys on purpose (`resolution`, `video_length`,
`force_fps`, `batch_size`, `negative_prompt`) and then appends sampler, cache,
attention and sparsity controls it derives from the model definition.

### 1.2 `shared/extra_settings.SettingDef` is the only declared schema

```python
@dataclass(frozen=True)
class SettingDef:
    key: str
    label: str
    type: str            # "integer" | "number" | "string" | "boolean"
    min: int | float | None
    max: int | float | None
    step: int | float | None
    visible: bool
    custom: bool          # value lives in settings.custom_settings[key]
```

There is **no** description, unit, group, enum list or default in the
definition. Consequences for Studio:

- ranges/steps/visibility are authoritative and must be used as-is;
- enum choices exist only where `node_registry` hand-builds them
  (`sample_solver`, `skip_steps_cache_type`, `skip_steps_multiplier`,
  `override_attention`) plus `resolution`;
- a parameter's default is its factory-settings value, not a schema field.

Keys registered through `_add_setting(...)`:
`alt_guidance_scale, alt_scale, attention_sparsity, audio_guidance_scale,
audio_scale, control_net_weight, control_net_weight2, control_net_weight_alt,
custom_sigmas, denoising_strength, embedded_guidance_scale, exaggeration,
flow_shift, guidance_scale, guidance2_scale, guidance3_scale,
image_refs_relative_size, input_video_strength, mask_expand, masking_strength,
motion_amplitude, num_inference_steps2, pace, sliding_window_*,
sub_parallel_window_*, switch_threshold, switch_threshold2, temperature,
top_k, top_p`.

Core queue keys that are **not** extra settings and therefore need a
presentation entry in Studio (`parameter-schema.js:CORE`): `resolution`,
`batch_size`, `num_inference_steps`, `seed`, `video_length`, `duration_seconds`,
`force_fps`, plus `prompt` / `negative_prompt` (dedicated fields).

## 2. Gaps between Generate and Workflow (1.6.1)

| Item | Generate (1.6.1) | Workflow inspector (1.6.1) |
|---|---|---|
| Values | raw JSON textarea only | `model.native_settings` form + advanced JSON |
| Ranges / steps | not enforced | `min`/`max`/`step` attributes |
| Defaults | shown as a full JSON blob | placeholder text, empty = model default |
| Modified state | none | none |
| Reset | none | none |
| Resolution list | free text | dropdown from the catalog |
| Media inputs | 3 role slots + advanced key picker | node ports |

The two views already read the same two endpoints, so 1.7 unifies them by
sharing the **adapter**, not by adding a backend.

## 3. The frontend contract Studio renders (`parameter-schema.js`)

```js
{
  key: "num_inference_steps",
  label: "Steps",
  description: "Denoising steps. More steps cost proportionally more time.",
  group: "sampling",          // presentation only
  type: "integer",            // from native_settings, else CORE fallback
  control: "stepper",         // derived, see controls.js:controlFor
  unit: "frames",             // opt-in, presentation only
  min: 1, max: null, step: 1, // API wins; CORE only fills what the API omits
  choices: [],                // API wins (enum or select)
  default: 30,                // the factory-settings value, never invented
  value: 45,
  modified: true,
  custom: false,              // write into settings.custom_settings
  disabled: false,
  source: "native" | "core",  // where label/range came from
  advanced: false
}
```

Rules enforced by the tests (`tests/test_parameter_ui.py`):

1. `native_settings` wins over the CORE fallback for label, type, min, max,
   step and choices.
2. A parameter is only rendered when the model's own data carries it
   (present in factory defaults, in the model's native settings, or in a
   capability rule such as "video output ⇒ frames/fps").
3. Two models with different capabilities never produce the same parameter
   list.
4. No default, range or enum is synthesised. `min: 1` is used only for the
   keys the queue itself rejects below 1 (steps, batch size, frames).
5. `image_*`, `video_*`, `audio_*`, `custom_guide`, `replace_voice_*` and
   `postprocessing_reference_images` are attachment keys, never parameters.
   The list is explicit because a prefix rule would also match
   `video_length`.

## 4. State and reset semantics (`parameter-state.js`)

| Operation | Effect |
|---|---|
| `setValue(key, value)` | writes one key (top level, or `custom_settings` for `custom` definitions); nothing else changes |
| `isModified(key)` | value differs from the factory default, epsilon = step/1000 for numbers |
| `resetField(key)` | restores that one default (deletes the key when there is no default) |
| `resetGroup(group)` | resets the fields of one section only |
| `resetAll()` | settings := factory defaults; **unknown keys and attached media survive** |
| `unknownKeys()` | keys the current schema does not describe; surfaced in the UI and preserved on submit |

Model switch (`reconcileForModel`): every previous key is carried, the new
model's defaults fill the gaps, and keys the new model does not declare are
reported (media keys separately) so the UI can offer "remove unsupported"
without ever deleting them silently.

## 5. Deliberately not done

- **No new backend endpoint.** Everything is read from `/api/models/{type}`
  and `/api/workflow/catalog`, so there is no second source of truth to keep
  in sync and no change to WanGP itself.
- **No descriptions from the API** — they do not exist. Studio supplies short
  help text for the core keys only; model-specific parameters show only what
  WanGP declares.
- **No invented ranges.** Where WanGP declares no maximum, the control is a
  number field with no upper bound rather than a slider with a made-up limit.
- **Editing `plugins/wan2gp-wanflow-ui`** — out of scope here; it is a
  vendored fork with its own sync guard and would need a matching fork commit.

## 6. Workflow inspector (ST17-05)

`canvas.js` runs inside a sandboxed `srcdoc` iframe that cannot fetch its own
dependencies, so `workflow.js` inlines the three modules (schema, state,
controls) and `controls.css` next to `canvas.js` when it builds the frame.

- `nativeSettingsHtml()` renders `Controls.inspectorMarkup()` with the id
  prefix `editNative_`, which is the historical scheme the per-node `update()`
  closures already bind to. The legacy renderer stays as a fallback for a stale
  asset set.
- `readNativeSettings()` reads `.ctl-body [data-key]` and validates through
  `P.coerce`, so an out-of-range value is dropped instead of written. Scoping to
  `.ctl-body` matters: the reset button in the field head also carries
  `data-key`.
- Sliders render two inputs; the numeric mirror is the source of truth on read,
  and the range keeps it in sync while dragging.
- The block uses `defaults: {}` on purpose: in a node, an empty control means
  "model default", so only explicit overrides live in `params.settings`. Reset
  clears the override instead of pinning the model default.
- Keys the node form already owns (steps, frames, seed, resolution, prompt) are
  filtered out (`NODE_OWNED_KEYS`) so there is never a second control for one
  value.
- Processor parameters and the LoRA stack keep their specialised controls, as
  the plan requires; they are not duplicated by the renderer.

## 7. Canvas keyboard contract (ST17-09)

| Key | Effect |
|---|---|
| Tab / Shift+Tab | Moves focus across nodes and ports |
| Enter / Space | Selects (Shift adds); on a port starts or completes a connection |
| Arrows / Shift+Arrows | Moves the selection by 10 px / 1 px |
| Delete / Backspace | Deletes the selection, focus goes to the next node |
| Escape | Cancels a pending connection, clears the selection |
| Ctrl+G / Ctrl+S | Group the selection / save |

Nodes are `role="group"` with `tabindex="0"` and an `aria-label` naming the
title, model and state; ports are real buttons with `aria-label="Input port …"`.
A keydown handler ignores events whose target is not the node itself, so
editing an inspector field can never move or delete a node.

## 8. Verification

- `tests/test_parameter_ui.py` - schema/state/renderer unit checks in Node
  against the shipped modules, plus static checks that the canvas reuses them.
- `tests/test_frontend_static.py` - asset wiring, DOM ids, syntax.
- `e2e/test_v17_inspector.py` - Generate: sections from metadata, Modified badge
  and scoped reset, invalid JSON rejected, JSON<->controls both ways, unknown key
  surviving reset-all, model switch, submitted payload.
- `e2e/test_v17_workflow_inspector.py` - canvas: modules present in the frame,
  `editNative_` ids, no duplicated node fields, range bounds reach the control,
  edit writes to the node, reset clears the override, invalid value rejected.
- `e2e/test_v17_canvas_keyboard.py` - focusable nodes/ports, arrow movement,
  Delete + focus handoff, Escape, keyboard connection, no key hijacking while
  typing.
