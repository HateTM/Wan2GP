# WanGP Cockpit — Progress & Engineering Roadmap

> Updated: 2026-12-26  
> Baseline: WanGP Cockpit `v2.1.0` (`plugins/wan2gp_studio/`) on WanGP `v24.01`

This document tracks completed engineering milestones, verification baselines, architectural rules, and the prioritized roadmap ahead for **WanGP Cockpit** (`plugins/wan2gp_studio/`).

---

## 1. Strategic Context & Competitive Baseline

Benchmarking against the Studio Dev plugin (`plugins/wangp-studio/` v0.85.5, introduced in WanGP v24) and Cockpit's architectural audit identified the highest-leverage gaps to close while preserving Cockpit's strengths:

- **Cockpit advantages to preserve**: native graph IR (`wan2gp-studio-graph` v1) with zero third-party UI runtime dependency, model-aware WanGP parameter schemas, integrated 3D Pose Camera modal, L1/L2/L3 SendTo protocol, and strict license/memory hygiene.
- **High-priority gaps addressed first**:
  1. Model-aware dynamic generator ports (so switching models immediately reflects real WanGP input/output capabilities).
  2. Honest, lossless ComfyUI workflow import/export backed by a declarative mapping registry and real-world regression corpus.
  3. Dynamic discovery of WanGP postprocessors/preprocessors and resilient long-graph execution (step memoization, retry-from-failed, run-to-node). Discovery shipped in `WF-005`, resilient execution in `WF-006`.

---

## 2. Completed Milestones

### Workspace Tooling & Documentation
- Added root workspace guide [`AGENTS.md`](../../../AGENTS.md) covering fork topology (`origin` vs `upstream`), venv/frontend/E2E commands, plugin contracts, and local `codegraph` CLI navigation.
- Established modular code hygiene rule: keep new functionality in focused submodules/packages rather than growing monolithic files.

### `WF-001` — Model-Aware Dynamic Generator Ports
**Status**: Done & verified (unit + Vitest + Playwright E2E)

- **Backend**:
  - Fixed `node_ports()` in [`graph/ir.py`](../graph/ir.py) to derive generator media input ports (`image_start`, `image_end`, `image_refs`, `video_control`, `video_continue`, `video_refs`, `audio_prompt`, `audio_reference`) from authoritative `wgp.get_model_def(mt)` `metadata["media_inputs"]` (including `control` flag accuracy and pruning inapplicable visual ports on `generate_audio`).
  - Wired authoritative `model_defs` through `validate_graph` and `execute_graph` in [`graph/runner.py`](../graph/runner.py).
  - Fixed `_merge_model_meta` in [`plugin.py`](../plugin.py) (`setdefault` precedence so full `model_def` metadata is preserved), exposed `ports_by_node` in `GET /api/graph/catalog`, and added `GET /api/graph/ports`.
- **Frontend**:
  - Added `createCatalogPortsResolver` in [`reactFlowAdapter.ts`](../frontend/src/features/workflow/reactFlowAdapter.ts), `syncNodePorts` and edge pruning on removed handles in [`graphStore.ts`](../frontend/src/features/workflow/graphStore.ts), and model-aware inspector switching with async `/api/graph/ports` fallback and toast feedback in [`GraphInspector.tsx`](../frontend/src/features/workflow/GraphInspector.tsx).

### `WF-003` — Declarative ComfyUI Node Mapping Registry
**Status**: Done & verified against real ComfyUI v0.3.73+ schemas

- Split ComfyUI import/export into the modular [`plugins/wan2gp_studio/graph/comfy/`](../graph/comfy/) package (removing the old monolithic `comfy.py`):
  - [`comfy/registry.py`](../graph/comfy/registry.py) — `ComfyMappingRegistry` (`DEFAULT_COMFY_REGISTRY`, `register_comfy_mapping`) covering:
    - Core & v0.3.73+: `UNETLoader`, `UnetLoaderGGUF`, `CheckpointLoaderSimple`, `CLIPLoader`/`VAELoader`/`DualCLIPLoader` (+ GGUF), `CLIPTextEncode` (SD/SDXL/Flux/Qwen Image 2.1 & Edit/ACE-Step), `EmptySD3LatentImage`, `EmptyFlux2LatentImage`, `EmptyLTXVLatentVideo`, `EmptyMiniMaxH3LatentAV`, `EmptyAceStep15LatentAudio`, `KSampler`/`KSamplerAdvanced`/`SamplerCustom*`, `ModelSamplingAuraFlow`/`ModelSamplingSD3`/`ModelSamplingFlux`/`ModelSamplingLTXV`/`MiniMaxH3SigmaShift`, `Reroute`, `Note`/`MarkdownNote`.
    - Video / Wan / LTX / MiniMax H3: `WanImageToVideo`, `WanFirstLastFrameToVideo`, `WanVaceToVideo`, `WanSoundImageToVideo`, `LTXVImgToVideo*`, `MiniMaxH3ImageToVideo`/`ReferenceToVideo`, `WanVideoSampler`, `VAEDecode`, `CreateVideo`, `SaveVideo`, `SaveWEBM`, `LoadVideo`, `VHS_*`.
    - Postprocess / BG Removal / LoRA / Audio: `UpscaleModelLoader`, `ImageUpscaleWithModel`, `RIFE VFI`/`FILM VFI`, `RemoveBackground` → `fibo2_rmbg3`, `ImageScale*`, `LoraLoader*`, `Power Lora Loader (rgthree)`, `SaveAudio*`/`SaveAudioOpus`.
  - Exposed `GET /api/graph/comfy-mappings` in [`plugin.py`](../plugin.py).

### `WF-002` — Lossless ComfyUI Import & Export
**Status**: Done & verified (UI v0.4 + API prompt + round-trip export + SPA diagnostics)

- [`comfy/extractors.py`](../graph/comfy/extractors.py) — parameter/model/upscale/LoRA extractors (including ComfyUI v0.3.73+ `properties.models[].name` hints and `flow_shift` propagation across `ModelSampling*` patches) and verbatim unsupported-entry serialization.
- [`comfy/ui_import.py`](../graph/comfy/ui_import.py) & [`comfy/api_import.py`](../graph/comfy/api_import.py):
  - Preserves unsupported ComfyUI nodes and edges verbatim in `graph["unsupported"] = {"nodes": [...], "edges": [...]}`.
  - Preserves ComfyUI comment notes in `graph["ui"]["comfy_notes"]` and extra sampler parameters in `node["ui"]["comfy_extra"]`.
  - Transparently bypasses `Reroute`, `ModelSampling*` patches, `VAEDecode`, and `CreateVideo`, and forwards media inputs wired through latent conditioning encoders (e.g. `LoadImage -> WanImageToVideo -> KSampler`).
  - Honestly flags context-free bare `KSampler` nodes as unsupported & lossless-preserved instead of synthesizing invalid generators.
  - Folds negative `CLIPTextEncode` prompts cleanly regardless of node order in JSON.
- [`comfy/exporter.py`](../graph/comfy/exporter.py) — restores preserved unsupported nodes, comment notes, extra properties, and links during `export_comfyui_ui()`.
- [`WorkflowView.tsx`](../frontend/src/features/workflow/WorkflowView.tsx) — displays the preserved unsupported nodes panel (`workflow-unsupported-panel`) with per-node removal and enriched import summary.

### `TEST-001` — ComfyUI Compatibility Corpus
**Status**: Done & verified

- Added 7 fixtures under [`tests/fixtures/comfyui/`](../tests/fixtures/comfyui/):
  - `comfyui_default_zimage_auraflow_ui.json` (modeled on ComfyUI v0.3.73 `default_workflow.json`)
  - `comfyui_wan_i2v_createvideo_ui.json`
  - `t2i_checkpoint_ksampler_ui.json`
  - `wan_i2v_vhs_reroute_ui.json`
  - `vhs_upscale_rife_ui.json`
  - `mixed_custom_nodes_lossless_ui.json`
  - `comfy_api_wan_mixed.json`
- Added [`tests/test_comfy_corpus.py`](../tests/test_comfy_corpus.py), expanded [`test_graph_ir.py`](../tests/test_graph_ir.py), [`test_graph_api.py`](../tests/test_graph_api.py), [`workflow.test.ts`](../frontend/src/features/workflow/workflow.test.ts), and [`e2e/test_spa_workflow.py`](../e2e/test_spa_workflow.py).

### Modular Architecture Refactoring (No Monoliths)
**Status**: Done & verified (zero behavioral regressions; full pytest + Playwright E2E + Vitest)

- **Backend**:
  - `plugin.py`: **1,988 → ~220 lines** — split into [`runtime_jobs.py`](../runtime_jobs.py), [`runtime.py`](../runtime.py) (510L), [`routes/{system,models,media,sendto,jobs,graphs}.py`](../routes/) and thin `WanGPStudioPlugin` facade.
  - `media_index.py` (**648 lines**) → [`media_index/{probe,index,__init__}.py`](../media_index/).
  - `graph/ir.py` (**639 lines**) → [`graph/ir/{schema,ports,normalize,validate,__init__}.py`](../graph/ir/).
  - `graph/executor.py` (**535 → ~240 lines**) + [`graph/exec_support.py`](../graph/exec_support.py).
  - `graph/comfy/ui_import.py` (**729 → 542 lines**) + [`graph/comfy/ui_context.py`](../graph/comfy/ui_context.py).
- **Frontend**:
  - `WorkflowView.tsx` (**760 → 523 lines**) → extracted [`WorkflowSidebar.tsx`](../frontend/src/features/workflow/WorkflowSidebar.tsx), [`WorkflowToolbar.tsx`](../frontend/src/features/workflow/WorkflowToolbar.tsx), [`WorkflowReports.tsx`](../frontend/src/features/workflow/WorkflowReports.tsx), [`workflowUtils.ts`](../frontend/src/features/workflow/workflowUtils.ts).
  - `GraphInspector.tsx` (**565 → 422 lines**) → extracted [`JsonParamsEditor.tsx`](../frontend/src/features/workflow/JsonParamsEditor.tsx) and [`PoseForNode.tsx`](../frontend/src/features/workflow/PoseForNode.tsx).
  - `PoseCameraModal.tsx` (**806 → 453 lines**) → extracted Three.js/R3F scene + `forceContextLoss()` lifecycle into [`PoseScene3D.tsx`](../frontend/src/features/pose-camera/PoseScene3D.tsx) (356L).
  - `schemaAdapter.ts` (**541 → 409 lines**) → extracted core group/parameter descriptors into [`schemaCore.ts`](../frontend/src/features/parameters/schemaCore.ts).

### `WF-005` — Dynamic WanGP Processor Catalog (Spatial / Temporal / Audio / Preprocessors)
**Status**: Done & verified (unit + opt-in live-registry check + Vitest + Playwright E2E)

- **Backend** — new modular package [`graph/processors/`](../graph/processors/), a thin adapter over WanGP's own discovery (`postprocessing/catalog`, the catalog behind Deepy's `wangp_postprocess`); no core edits:
  - [`processors/host.py`](../graph/processors/host.py) — lazy bridges to the registries. A process counts as headless until WanGP has *registered* a processor (the registry modules are imported by Deepy's engine everywhere), so tests and E2E harnesses never import the core for discovery.
  - [`processors/catalog.py`](../graph/processors/catalog.py) — cached snapshot (10 s): every registered spatial / temporal / audio processor merged across image / video / audio with `status` (`enabled` / `unknown` / `disabled` + `reason_disabled`), parameter descriptors, default scale and `weights` status (`installed` / `missing` / `not_required` / `unknown`; nothing is downloaded). `set_catalog_provider()` is the injection seam for tests and headless harnesses.
  - [`processors/params.py`](../graph/processors/params.py) — resolves node params against the catalog: legacy serialized values (`lanczos2`, `rife4`, `seedvr2*4`) and top-level `prompt` / `replace_voice_sample` decode to the canonical form; unknown, disabled, missing and out-of-range values become validation errors.
  - [`processors/dispatch.py`](../graph/processors/dispatch.py) — builds the `WanGPSession` job (`submit_media_postprocessing` / `submit_audio_remux` / `submit_audio_postprocessing`) with the processor value (`seedvr2*4`) and its parameters in the slot dictionary — fixing the former pass-through of processor parameters as top-level task settings.
  - [`processors/preprocessors.py`](../graph/processors/preprocessors.py) — control-guide preprocessors (DWPose, depth, canny, scribble, flow, gray) with weight status. WanGP applies them inside generation, so they are listed, not run (see `WF-008`).
- **API & validation**: `processors` in `GET /api/graph/catalog` and `GET /api/graph/processors[?refresh=true]`; `validate_graph` stays pure and takes the catalog by injection (`processor_catalog=`), so `/api/graph/validate`, run start and the executor check `postprocess` nodes against live capabilities (processor known and enabled, parameters valid, processor accepts the media kind wired into the node) and fall back to structural checks in headless/mock sessions.
- **Canonical node params**: `{"process_type", "method": <process id>, "parameters": {"multiplier": 2, …}}` — the scale now travels in `parameters.multiplier`. The built-in upscale template and the ComfyUI importer emit canonical ids (`lanczos`, `rife` with the node's own multiplier instead of a fixed `rife4`); graphs saved earlier run unchanged.
- **Frontend**: [`PostprocessEditor.tsx`](../frontend/src/features/workflow/PostprocessEditor.tsx) (339L) in the inspector — stage → processor → parameters (scale, sliders, selects, prompts, audio file inputs with Media Center picker). Processors are filtered by the media kind wired into the node, disabled ones stay visible but unselectable, weights status is shown. Built on the pure logic of [`postprocessParams.ts`](../frontend/src/features/workflow/postprocessParams.ts) (236L); a postprocess node added from the palette starts from the first selectable processor; the JSON editor stays as the fallback when no catalog is available.
- **Tests**:
  - [`test_graph_processors.py`](../tests/test_graph_processors.py) + [`test_graph_processors_engine.py`](../tests/test_graph_processors_engine.py) — catalog adapter, value decoding, params, graph validation, dispatch, executor, cache, preprocessors and HTTP API (53 tests) on the shared fixture [`tests/fixtures/processors/catalog_sample.json`](../tests/fixtures/processors/catalog_sample.json).
  - Opt-in [`test_graph_processors_live.py`](../tests/test_graph_processors_live.py) — `WAN2GP_STUDIO_LIVE_PROCESSORS=1` reads the real WanGP registries in a subprocess (21 video / 13 image / 4 audio processors with the built-in handlers; stages equal `postprocessing.catalog`, every guide preprocessor is one `get_preprocessor` handles).
  - Vitest [`postprocessParams.test.ts`](../frontend/src/features/workflow/postprocessParams.test.ts) (25 tests) and Playwright [`e2e/test_spa_workflow_processors.py`](../e2e/test_spa_workflow_processors.py) (catalog-driven selectors, legacy decoding, canonical params saved through the API, run dispatch `seedvr2*4`, server-side rejection of an unknown processor) — the same fixture as pytest.

### `WF-006` — Step Memoization, Retry from Failed Node & Run Up to This Node
**Status**: Done & verified (unit + Vitest + Playwright E2E)

- **Content hashes** — new [`graph/cache.py`](../graph/cache.py) on the ancestry helpers of [`graph/scope.py`](../graph/scope.py):
  - `H(node) = digest(node_type, enabled, normalized_params, upstream_hashes)`. Normalized params are what the executor acts on: the WanGP task settings of a generation node (`build_task_settings`, so `steps: "30"` and `num_inference_steps: 30` hash alike), the canonical processor and parameters of a `postprocess` node (`resolve_postprocess`: legacy `lanczos2` ≡ `lanczos` × 2), the resolved file of an input node, the coerced numbers of ffmpeg nodes. Titles, positions and UI-only params are ignored.
  - Upstream hashes are `(source port, target port, H(source))` sorted by target port: ports are keyed by name, but the order of the values reaching one port is meaningful (`ffmpeg_concat`, variadic `image_refs`). A placeholder in the params (`{{style}}`, `$name`) adds the node declaring the variable, even without an edge.
  - Typed and wired files are identified by path, size and mtime, so replacing a file at the same path invalidates the cache.
  - **Random seeds**: a node with `seed < 0` (a non-numeric seed, or — for a generation node — none at all) is *volatile* and never reused on its own. Everything it feeds runs again too, because each output also records a signature of its exact input values and is reused only when hash and signature both match.
- **Persistence**: every run record keeps `node_outputs` (hash, input signature, port values, files with fingerprints, declared variables) in memory and in `studio_runs.json` — the record schema now lives in [`graph/run_record.py`](../graph/run_record.py), extracted from `runner.py`. The cache index spans all runs, newest first, through the runner's `history_provider`, so outputs survive restarts.
- **Executor** ([`graph/executor.py`](../graph/executor.py)): `reuse=OutputReuse(…)` takes a matching output instead of running (node state `reused`, variables re-declared, the entry copied into the run's own checkpoint); `scope=` limits the run (other nodes report `excluded`; validation and preflight cover the scope only). ffmpeg outputs are content-addressed (`<node>_<hash>_trim.mp4`) and published atomically by [`graph/media_ops.py`](../graph/media_ops.py).
- **Run actions**: `GraphRunner.start_run(…, reuse_cached=, up_to=)`, `retry_run(run_id, graph?, inputs?)` (continues a failed or cancelled run with the outputs it completed, random ones included; an edited node simply runs), `cache_report(graph)`.
- **API**: `POST /api/graph/runs` gains `reuse_cached` and `up_to`; `POST /api/graph/runs/{run_id}/retry`; `POST /api/graph/cache/check`. Snapshots expose `node_outputs`, `node_hashes`, `reused`, `up_to`, `retry_of`, `failed_node`; run errors map to HTTP in one place (`graph_run_errors`).
- **Frontend**: toolbar toggle **Reuse cached outputs** (opt-in, remembered in `localStorage`) and **Retry from failed node**; **Run up to this node** in the node context menu ([`WorkflowNodeMenu.tsx`](../frontend/src/features/workflow/WorkflowNodeMenu.tsx)) and in the inspector; node badges `cached` / `reused` / `not run`. Run handling moved out of `WorkflowView.tsx` (525 → 501 lines) into the hook [`useWorkflowRuns.ts`](../frontend/src/features/workflow/useWorkflowRuns.ts) over the pure logic of [`workflowCache.ts`](../frontend/src/features/workflow/workflowCache.ts).
- **Tests**: [`test_graph_cache.py`](../tests/test_graph_cache.py) (18: hash stability and sensitivity, canonical postprocess hashing, edge order, variable dependencies, file fingerprints, volatility, signatures, entries, reuse plan, scope) and [`test_graph_resume.py`](../tests/test_graph_resume.py) (13: executor reuse / edited node / random seed / missing files / variables, run-up-to, content-addressed media outputs, runner reuse / retry / run-up-to / persisted history, HTTP API); Vitest [`workflowCache.test.ts`](../frontend/src/features/workflow/workflowCache.test.ts) (7); Playwright [`e2e/test_spa_workflow_cache.py`](../e2e/test_spa_workflow_cache.py).

---

### `UX-001` — Starter Workflow Templates & Guided Onboarding
**Status**: Done & verified (unit + Vitest + Playwright E2E)

- **Templates** — `graph/templates.py` became the package [`graph/templates/`](../graph/templates/): [`base.py`](../graph/templates/base.py), [`starters.py`](../graph/templates/starters.py) (the six former built-ins, now `category: basics`), [`pipelines.py`](../graph/templates/pipelines.py) and [`adapt.py`](../graph/templates/adapt.py). Six pipelines cover the core WanGP families: Text → Image → Upscale (Flux / Z-Image / Qwen Image), Image → Video → Spatial + Temporal Upscale (Wan / LTX2 / MiniMax H3), Video → Control / Edit (VACE / Wan Control), Image → Edit (Qwen Image Edit / Kontext), Image → Remove Background (`fibo2_rmbg3`), Text → Music (ACE-Step).
- **Adapted to the installation** — a generation node carries `params._role` (`t2i`, `edit_image`, `bg_removal`, `i2v`, `video_control`, `audio`). `Adapter.pick_model` takes an installed model (`availability.available`) of the role's family by `main_output`, then any installed model of that output; `t2i` avoids edit / Kontext / RMBG models. A `postprocess` stage takes the first `enabled` processor of its stage and media kind with weights `installed` / `not_required` / `unknown`, else the usual one (`lanczos`, `rife`).
- **Port-driven shape** — an edge whose bound model has no such input is dropped (`node_ports`) together with the orphaned input node, and the reason goes to `notes`: with only a text-to-video model installed, Image → Video becomes a working text-to-video pipeline.
- **`GET /api/graph/templates`** — 12 entries with `category`, `category_label`, `graph`, `ready`, `missing`, `notes`, `models` (node → `model_type`) and `steps` (node titles in graph order). `ready` is false when a role found no installed model or a stage has no enabled weighted processor.
- **Frontend** — [`WorkflowTemplatePicker.tsx`](../frontend/src/features/workflow/WorkflowTemplatePicker.tsx) (`React.lazy`, its own 3.95 kB chunk): All / Basics / Pipelines tabs, search over name, description and step titles, cards with the step chain, bound model names and the reason a template is `Not ready`. It opens from the empty canvas (`WorkflowEmptyState`), the **Templates** toolbar button and **Browse all templates…** in the sidebar; with nodes on the canvas it says they will be replaced. The sidebar quick list stays, dimmed with the reason in a tooltip. Pure logic in [`workflowTemplates.ts`](../frontend/src/features/workflow/workflowTemplates.ts).
- **Tests**: [`test_graph_templates.py`](../tests/test_graph_templates.py) (15: role binding, available-over-absent, missing models, port-driven pruning, processor readiness, headless shape, the endpoint); Vitest [`workflowTemplates.test.ts`](../frontend/src/features/workflow/workflowTemplates.test.ts) (6); Playwright [`e2e/test_spa_workflow_templates.py`](../e2e/test_spa_workflow_templates.py) (empty-canvas entry, tabs, search, one-click load of the model-bound graph, replace warning, sidebar list).

### `WF-004` — Reusable Subgraph / Recipe Macro Nodes
**Status**: Done & verified (unit + Vitest + Playwright E2E)

- **Native Studio IR macro node** — `type: "subgraph"` carries a self-contained Studio IR subgraph and a typed input/output interface inside `params.subgraph` (`interface.inputs[].targets[]`, `interface.outputs[].source`, plus optional per-node `params.overrides` of shape `"<innerId>.<paramKey>"`). Embedded snapshots keep `.studio.json`, run records, Repeat and sidecars self-contained without external recipe lookups.
- **Backend package** — new [`graph/subgraph/`](../graph/subgraph/) package: `interface.py` (`normalize_interface`, `build_macro_node` — boundary-port derivation with clean unique names), `expand.py` (`expand_graph` — pure recursive flattening with deterministic `<macro>/<inner>` ids, boundary edge rewiring, fan-out `targets`, overrides, disabled-macro propagation, `{{inner.text}}` placeholder rewrite, depth limit 8; `scope_for_up_to` for macro `up_to` runs), and `__init__.py` facade. `macro_ports` support added in `graph/ir/ports.py` and `SUBGRAPH_NODE_TYPE` in `graph/ir/schema.py`.
- **Flatten on validate/run, unchanged engine** — `validate_graph` and `execute_graph` expand macros first; `GraphRunner.start_run` expands once for scope/validation/execution while storing the macro IR in the run record. `_BRACE_PLACEHOLDER` in `graph/nodes.py` accepts `/` so inner node variable placeholders like `{{macro/inner.text}}` substitute and resolve dependencies. Inner leaf ids do not enter content hashes, so step memoization is shared between standalone steps and steps inside macros; retry from a failed macro reuses completed inner `node_outputs`. `GraphRunner` aggregates inner leaf states into a single top-level macro badge in `record["nodes"]` and SSE `node` events; `cache_report` aggregates macro `cached` flags.
- **Recipes & API** — `BlockStore` accepts optional `interface` (stored as `kind: "macro"`) alongside legacy flat blocks. New pure-transform endpoints `POST /api/graph/subgraphs/collapse` and `POST /api/graph/subgraphs/expand`; `/api/graph/blocks` validates macro interfaces; ComfyUI export expands macros first.
- **Frontend** — pure canvas logic in `subgraph.ts` (`collapseFlowSelection`, `explodeFlowMacro`, `flowNodePorts`, `macroPortsFromInterface`); store actions `collapseSelectedToMacro` / `explodeMacro` in `graphStore.ts` (`syncNodePorts` and `irToReactFlow` derive macro ports from the interface). Toolbar **Collapse to macro** button, context-menu and inspector **Expand macro (ungroup)** (including fan-out restoration), dedicated `SubgraphInspector.tsx` (interface, inner nodes, parameter overrides, **Save as recipe**), and sidebar recipe insertion of macro blocks as one node.
- **Tests**: [`test_graph_subgraph.py`](../tests/test_graph_subgraph.py) (18), Vitest [`subgraph.test.ts`](../frontend/src/features/workflow/subgraph.test.ts) (5), Playwright [`e2e/test_spa_workflow_subgraph.py`](../e2e/test_spa_workflow_subgraph.py) (2).

---

## 3. Verification Baseline (2026-12-26, after `WF-004`)

| Suite | Command | Result |
|---|---|---|
| Backend unit, IR, API, ComfyUI corpus, processor catalog, step memoization, starter templates & macro subgraphs | `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests -q` | **234 passed, 5 skipped** (3 = opt-in live catalog), 0 failed |
| Every browser E2E module (all 11 files under `e2e/`, incl. macro subgraphs) | `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/e2e -q` | **15 passed, 0 failed** |
| Combined Python suite | `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests plugins/wan2gp_studio/e2e -q` | **249 passed, 5 skipped, 0 failed** |
| Real WanGP processor registries (opt-in, host GPU) | `WAN2GP_STUDIO_LIVE_PROCESSORS=1 env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests/test_graph_processors_live.py -q` | 2 passed, 1 environment-bound failure on this host (`dlss5` disabled: RTX 30+ required; unrelated to WF-004) |
| Frontend TypeScript check | `npm --prefix plugins/wan2gp_studio/frontend run typecheck` (also run by `npm run build`) | **0 errors** |
| Frontend Vitest unit tests | `npm --prefix plugins/wan2gp_studio/frontend test` | **16 files / 106 tests passed** |
| Frontend production SPA bundle | `npm --prefix plugins/wan2gp_studio/frontend run build` | Built into committed `web/spa/` (lazy `WorkflowView` chunk 59.85 kB, `WorkflowTemplatePicker` chunk 3.95 kB) |

---

## 4. Engineering Guardrails

1. **No monoliths**: keep modules focused (~150–400 lines per responsibility) by organizing growing subsystems into packages (following the `graph/comfy/` pattern).
2. **Core alignment**: avoid unnecessary changes to core WanGP files outside `plugins/wan2gp_studio/` (and the two fork quantization fixes in `shared/qtypes/`).
3. **Single runtime/queue**: never call `shared.api.init()` inside the plugin; submit work through the running WanGP session.
4. **SPA build & lazy boundaries**: rebuild and commit `plugins/wan2gp_studio/web/spa/` after frontend edits; keep heavy views `React.lazy`-loaded.
5. **License hygiene**: `plugins/wan2gp_studio/` is Apache-2.0; never copy GPL code or code from incompatible plugins.

---

## 5. Roadmap Ahead

### P1 — High-Impact Product Differentiators (next up: `TEST-002`)

#### 3. `TEST-002` — Live GPU Acceptance & End-to-End Regression
- Extend [`scripts/gpu_acceptance.py`](../scripts/gpu_acceptance.py) to validate:
  - Model-aware port discovery against real loaded WanGP models.
  - The processor catalog against the real registered processors, and a `postprocess` node run on GPU (one spatial, one temporal and one audio stage).
  - Importing a ComfyUI workflow fixture and executing the resulting Studio IR graph on GPU.
  - Step memoization cache hit vs invalidation behavior on real generation runs (including macro-wrapped chains).

#### 4. `PERF-001` — Bundle, Cold-Start & Canvas Performance Audit
- Verify `React.lazy` split boundaries and chunk budgets in `web/spa/`.
- Audit React Flow re-render isolation, media object-URL eviction (`windowCache.ts`), and Three.js/R3F disposal (`forceContextLoss()`) under long editing sessions.

---

### P2 — Refactoring, Canvas UX & Extended ComfyUI Coverage

#### 5. Optional Follow-Up Splits & Cleanup
- `GenerateView.tsx` (496 lines) and `ParameterForm.tsx` (407 lines) are still moderate in size; split into subcomponents/hooks if they grow during upcoming feature work.
- Further decompose `graph/comfy/ui_import.py` (542 lines) by extracting the Pass-2 edge resolver if ComfyUI edge-mapping rules expand.
- `PostprocessEditor.tsx` (339 lines): extract `ParameterControl` into its own module once it gains more control kinds.
- `graph/runner.py` still holds the per-run progress/node callbacks of `_run_worker`; move them beside `run_record.py` once runner work comes up again.

#### 6. Canvas Editing Ergonomics
- Multi-select / box selection, keyboard shortcuts (duplicate, disable/bypass node, auto-layout, fit-to-selection), undo/redo history stack, and node search/quick-add palette (`Ctrl+K` / double-click canvas).

#### 7. `WF-007` — Extended ComfyUI Ecosystem Registry
- Expand `graph/comfy/registry.py` and `tests/fixtures/comfyui/` with additional popular ComfyUI workflows based on real ComfyUI core & ecosystem schemas:
  - ControlNet (`ControlNetApplyAdvanced` → WanGP control image/depth/pose preprocessors when mapped)
  - IP-Adapter / Style Reference workflows
  - Impact Pack / Detailer diagnostics and partial-import quick-fixes
  - Batch / Multi-pass Latent Refiner (`KSamplerAdvanced` two-stage upscale/refine)

#### 8. `WF-008` — Standalone Preprocess Node (Control-Guide Extraction)
- `WF-005` lists WanGP's control-guide preprocessors (pose, depth, canny, scribble, flow, gray) with their weight status, but the graph cannot run them: WanGP applies them inside generation (`video_prompt_type`) and has no media → control-map entry point.
- Scope: a `preprocess` node (image / video in → control map out) feeding a generation node's `image_guide` / `video_guide` in raw mode, built on `preprocessing.processors.get_preprocessor` with decode → annotate → encode handled in the plugin; requires GPU acceptance.
