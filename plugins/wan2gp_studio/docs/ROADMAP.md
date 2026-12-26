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
  3. Dynamic discovery of WanGP postprocessors/preprocessors and resilient long-graph execution (step memoization, retry-from-failed, run-to-node).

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

---

## 3. Verification Baseline (2026-12-26)

| Suite | Command | Result |
|---|---|---|
| Backend unit, IR, API & ComfyUI corpus | `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests -q` | 117 passed, 2 skipped, 0 failed |
| Browser E2E (Workflow + 3D Pose Camera in Chromium) | `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/e2e/test_spa_workflow.py plugins/wan2gp_studio/e2e/test_spa_pose_camera.py -q` | 3 passed, 0 failed |
| Combined Python suite | `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests plugins/wan2gp_studio/e2e/test_spa_workflow.py plugins/wan2gp_studio/e2e/test_spa_pose_camera.py -q` | **120 passed, 2 skipped, 0 failed** |
| Frontend TypeScript check | `npm --prefix plugins/wan2gp_studio/frontend run typecheck` | **0 errors** |
| Frontend Vitest unit tests | `npm --prefix plugins/wan2gp_studio/frontend test` | **12 files / 63 tests passed** |
| Frontend production SPA bundle | `npm --prefix plugins/wan2gp_studio/frontend run build` | Built into committed `web/spa/` |

---

## 4. Engineering Guardrails

1. **No monoliths**: keep modules focused (~150–400 lines per responsibility) by organizing growing subsystems into packages (following the `graph/comfy/` pattern).
2. **Core alignment**: avoid unnecessary changes to core WanGP files outside `plugins/wan2gp_studio/` (and the two fork quantization fixes in `shared/qtypes/`).
3. **Single runtime/queue**: never call `shared.api.init()` inside the plugin; submit work through the running WanGP session.
4. **SPA build & lazy boundaries**: rebuild and commit `plugins/wan2gp_studio/web/spa/` after frontend edits; keep heavy views `React.lazy`-loaded.
5. **License hygiene**: `plugins/wan2gp_studio/` is Apache-2.0; never copy GPL code or code from incompatible plugins.

---

## 5. Roadmap Ahead

### P0 — Next Up (Highest Value)

#### 1. `WF-005` — Dynamic WanGP Processor Catalog (Spatial / Temporal / Audio / Preprocessors)
- **Problem**: `postprocess` methods in `graph/ir.py`, `graph/native_settings.py`, and `GraphInspector.tsx` are statically enumerated instead of reading WanGP's live spatial upsamplers (`docs/SPATIAL_UPSAMPLERS.md`), temporal upsamplers (`docs/TEMPORAL_UPSAMPLERS.md`), audio processors (`docs/AUDIO_PROCESSORS.md`), and preprocessors.
- **Scope**:
  - Add a clean backend discovery module (`plugins/wan2gp_studio/graph/processors.py`) querying WanGP's registered spatial/temporal/audio/preprocessor registries and weight/availability status.
  - Expose `processors` in `GET /api/graph/catalog` and validate `postprocess` methods/parameters against live capabilities (falling back cleanly in headless/mock sessions).
  - Render dynamic processor selectors and dynamic parameter controls in `GraphInspector.tsx`.
  - Add unit + E2E tests verifying dynamic processor catalog loading and parameter serialization.

#### 2. `WF-006` — Step Memoization, Retry from Failed Step & Run Up to This Node
- **Problem**: Editing a downstream prompt/upscale parameter or recovering from a mid-graph failure currently re-executes every upstream generation from scratch.
- **Scope**:
  - Compute deterministic content hashes per node `(node_type, enabled, normalized_params, sorted_upstream_output_hashes)` in a dedicated module (`plugins/wan2gp_studio/graph/cache.py`).
  - Persist completed node outputs/artifact pointers in run state (`graph/store.py` / `graph/runner.py`) with an opt-in/toggleable **"Reuse cached outputs"** mode (respecting seed/randomize semantics so randomized nodes re-run intentionally).
  - Add backend endpoints/actions for **Retry from failed node** and **Run up to node `<id>`** (partial DAG execution).
  - Add per-node context actions and run-bar controls in `WorkflowView.tsx` with cached/reused badges.

---

### P1 — High-Impact Product Differentiators

#### 3. `UX-001` — Starter Workflow Templates & Guided Onboarding
- Curated, ready-to-run Cockpit graph templates covering core WanGP pipelines:
  - Text → Image (Flux / Z-Image / Qwen Image)
  - Image → Video → Spatial + Temporal Upscale (Wan / LTX2 / MiniMax H3)
  - Video Edit / Control / Animate (VACE / Wan Control)
  - Image Edit / Background Removal (`fibo2_rmbg3`)
  - Audio / Music Generation (ACE-Step)
- One-click template picker modal on empty canvas or toolbar menu, adapted to installed WanGP models.

#### 4. `WF-004` — Reusable Subgraph / Recipe Macro Nodes
- Allow users to collapse a multi-node chain (e.g. Prompt Enhancer → Generate → Upscale) into a reusable macro/subgraph node with typed exposed inputs/outputs, stored as native Studio IR subgraphs.

#### 5. `TEST-002` — Live GPU Acceptance & End-to-End Regression
- Extend [`scripts/gpu_acceptance.py`](../scripts/gpu_acceptance.py) to validate:
  - Model-aware port discovery against real loaded WanGP models.
  - Importing a ComfyUI workflow fixture and executing the resulting Studio IR graph on GPU.
  - Step memoization cache hit vs invalidation behavior on real generation runs.

#### 6. `PERF-001` — Bundle, Cold-Start & Canvas Performance Audit
- Verify `React.lazy` split boundaries and chunk budgets in `web/spa/`.
- Audit React Flow re-render isolation, media object-URL eviction (`windowCache.ts`), and Three.js/R3F disposal (`forceContextLoss()`) under long editing sessions.

---

### P2 — Refactoring, Canvas UX & Extended ComfyUI Coverage

#### 7. Optional Follow-Up Splits & Cleanup
- `GenerateView.tsx` (496 lines) and `ParameterForm.tsx` (407 lines) are still moderate in size; split into subcomponents/hooks if they grow during upcoming feature work.
- Further decompose `graph/comfy/ui_import.py` (535 lines) by extracting the Pass-2 edge resolver if ComfyUI edge-mapping rules expand.

#### 8. Canvas Editing Ergonomics
- Multi-select / box selection, keyboard shortcuts (duplicate, disable/bypass node, auto-layout, fit-to-selection), undo/redo history stack, and node search/quick-add palette (`Ctrl+K` / double-click canvas).

#### 9. `WF-007` — Extended ComfyUI Ecosystem Registry
- Expand `graph/comfy/registry.py` and `tests/fixtures/comfyui/` with additional popular ComfyUI workflows based on real ComfyUI core & ecosystem schemas:
  - ControlNet (`ControlNetApplyAdvanced` → WanGP control image/depth/pose preprocessors when mapped)
  - IP-Adapter / Style Reference workflows
  - Impact Pack / Detailer diagnostics and partial-import quick-fixes
  - Batch / Multi-pass Latent Refiner (`KSamplerAdvanced` two-stage upscale/refine)
