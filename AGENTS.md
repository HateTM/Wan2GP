# Wan2GP Workspace Instructions

## Repository Overview & Fork Topology

WanGP (`v24.01`) is a generative media suite (video, image, audio, speech, 3D, Worlds) built on Gradio/FastAPI with MMGP VRAM offloading, the Deepy assistant runtime, an MCP server, a Python API, and a plugin system.

- **Remotes**: `origin` is `HateTM/Wan2GP`; `upstream` is `deepbeepmeep/WanGP` (`upstream/main`).
- **Fork deltas vs. `upstream/main`**: Core is intentionally kept aligned with upstream. This fork adds:
  1. `plugins/wan2gp_studio/` — **WanGP Cockpit** (`v2.1.0`), a React 19 + TypeScript SPA served at `/cockpit/` as an embedded WanGP tab/app.
  2. Small quantization fixes in `shared/qtypes/gguf.py` (activation scaling for FP16 Q8_1 overflow in llama.cpp CUDA kernels) and `shared/qtypes/nvfp4.py` (scalar `weight_scale` support in `Int8TensorwiseEmbedding` / `apply_pre_quantization`).
- Avoid unnecessary edits to core files when functionality belongs in a plugin.
- **Tracked vs. local plugins**: `.gitignore` ignores `/plugins/wan2gp-*/` and `/plugins/wangp-*/` (except `plugins/wan2gp-ming-image/` and force-tracked `plugins/wan2gp_studio/`). Locally cloned third-party plugins (such as `plugins/wangp-studio/` — Studio Dev at `/studio-dev`, which has its own `AGENTS.md`) are separate git checkouts; do not confuse `plugins/wangp-studio/` with `plugins/wan2gp_studio/` (**WanGP Cockpit**, `/cockpit`).

## Major Directories

- `wgp.py` — Main monolith: Gradio WebUI, generation queue, headless CLI (`--process`), Deepy CLI (`--ask-deepy`), and MCP entrypoint (`--mcp`).
- `shared/` — Core runtime libraries:
  - `api.py` (`WanGPSession`, `init`, `submit_task`) — in-process Python API.
  - `deepy/` — Deepy Prime/Zero runtime, hybrid ASGI server, thumbnails, plugin jobs.
  - `mcp/` — MCP server and agent toolboxes.
  - `utils/` — `plugins.py`, `plugin_navigation.py`, workspaces, config, media helpers.
  - `qtypes/` — Quantization backends (GGUF, NVFP4, INT8 ConvRot, FP8/FP4).
  - Attention kernels (`attention.py`, `sage2_core.py`, `sol_core.py`), `remote_llm/`, `prompt_enhancer/`, `gradio/`.
- `models/` — Model family packages and handlers (`wan/`, `flux/`, `flux3/`, `ltx2/`, `qwen/`, `minimax_h3/`, `TTS/`, 3D models, etc.).
- `defaults/` & `profiles/` — Model definition JSONs and built-in presets/finetunes.
- `preprocessing/` & `postprocessing/` — Preprocessors (DWPose, Depth Anything, SAM 3.1, MatAnyone, RAFT) and postprocessors (spatial/temporal upsamplers, audio processors, 3D refiners).
- `mmgp/` — Bundled Memory Management for the GPU Poor (`mmgp` 4.3.0) offload library.
- `plugins/` — Bundled WanGP apps (`media_flow`, `showrunner`, `soulmancer`, `models_manager`, `wandini`, `plugin_manager`, `sample`, etc.) and `plugins/wan2gp_studio/` (WanGP Cockpit).
- `installation/` & `manager/` — Installer/version-catalog engine (`python -m installation ...`) and Tauri desktop app (`WanGP Manager`).
- `scripts/` — Launch/install utilities (`run.bat`/`run.sh`, `sync_version.py`, `gputrim.py`, `sol_diagnostic.py`). Local launch flags live in `scripts/args.txt`.
- `wangp-agent/` — `SKILL.md` guide for agents operating WanGP via MCP or Python API.
- `docs/` — Project documentation.

## Environment & Commands

Use the repo virtual environment rather than system Python:
- Windows: `env_uv/Scripts/python.exe` (Python 3.11.14 uv venv)
- Linux: `env_uv/bin/python`

Note: `pytest` is not installed by `requirements.txt` alone; install `pytest` (and `httpx` for FastAPI `TestClient`) into the venv if missing. `shared.utils` imports `diffusers` (`diffusers==0.36.0`) at package init, so tests importing `shared.*` require core dependencies.

### Core WanGP
- Run WebUI: `env_uv/Scripts/python.exe wgp.py` (or `scripts/run.bat` / `scripts/run.sh`, which reads `envs.json` and `scripts/args.txt`).
- Headless queue validation: `env_uv/Scripts/python.exe wgp.py --process <queue.zip|settings.json> --dry-run`
- Check version sync (`wgp.py` vs `shared/version.json`): `env_uv/Scripts/python.exe scripts/sync_version.py --check`
- Manager build catalog (CI): `env_uv/Scripts/python.exe -m installation.version_catalog`

### WanGP Cockpit (`plugins/wan2gp_studio/`)
- Frontend (`cd plugins/wan2gp_studio/frontend`):
  - `npm ci`
  - `npm test` — Vitest unit tests (Node environment)
  - `npm run typecheck` — `tsc --noEmit` (strict mode, `noUnusedLocals`, `noUnusedParameters`)
  - `npm run build` — `tsc --noEmit && vite build` into `plugins/wan2gp_studio/web/spa/` (**must be rebuilt and committed** after editing `frontend/src/`)
  - `npm run dev` — Vite dev server (proxies `/api` → `WANGP_DEV_TARGET` or `http://127.0.0.1:7860/cockpit/api`)
- Backend unit tests: `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/tests -q`
- Browser E2E tests (Playwright + live uvicorn):
  - `env_uv/Scripts/python.exe -m playwright install chromium`
  - `env_uv/Scripts/python.exe -m pytest plugins/wan2gp_studio/e2e -q`
- GPU acceptance (live GPU/WanGP): `env_uv/Scripts/python.exe plugins/wan2gp_studio/scripts/gpu_acceptance.py`

### Other Test Suites & Builds
- `env_uv/Scripts/python.exe -m pytest shared/remote_llm/tests -q`
- `shared/mps/test_*.py` — macOS Apple Silicon MPS verification scripts.
- `manager/` — Tauri desktop wrapper (`npm run build`, `npm run build:installer`, `npm run build:appimage`).

## Architecture Boundaries & Conventions

### Plugin & Web App Contracts
- **Single runtime/queue**: In-process plugins must **never** call `shared.api.init()` or start a second generation runtime. Use the injected `api_session` or `self.deepy.web_session()` to submit work to the running WanGP WebUI queue.
- **No preview buffering in backend memory**: Do not retain PIL images or MP4 preview bytes in plugin web-app memory.
- **Embedded app contract (WanGP ≥ 19.0)**: Fullscreen web apps declare `app_url` and `fullscreen: true` in `plugin_info.json`, matching `add_tab(...)` and `register_web_app(WEB_PATH, ...)` (WanGP refuses to load a plugin if these disagree). Embedded SPAs load at `<WEB_PATH>/?embedded=1` in a same-origin iframe (`X-Frame-Options: SAMEORIGIN`, `CSP: frame-ancestors 'self'`) and listen for host `{wangpWebView: "hidden" | "shown"}` messages to pause polling while hidden.
- **Workspace storage**: Never write plugin state JSON files directly into `workspaces/` — core `WorkspaceStore` treats `workspaces/*.json` as workspace manifests and forces Safe Mode. Cockpit stores state under `<workspaces>/studio/`.

### WanGP Cockpit (`plugins/wan2gp_studio/`) Specifics
- **Intentional internal naming**: Public name is **WanGP Cockpit** at `/cockpit`, while the directory (`plugins/wan2gp_studio`), Python package/class (`wan2gp_studio`, `WanGPStudioPlugin`), state folder (`workspaces/studio/`), `STUDIO_*` env vars, `studio-api-base` meta tag, `studio_sendto`/`studio_pose_camera` keys, IR id `wan2gp-studio-graph`, and `studio` export format are kept unchanged for compatibility with saved data.
- Keep the plugin version synchronized across `plugin_info.json`, `plugin.py`, and SPA UI (`test_cutover_and_sse_resume.py` enforces this).
- Workflow runs on Cockpit's native `graph/` engine (`ir.py`, `store.py`, `comfy.py`, `native_settings.py`, `nodes.py`, `executor.py`, `runner.py`) with no `wan2gp-wanflow-ui` dependency. Legacy `/api/workflow/*` and vanilla UI were removed in 2.0.0 (rollback tag: `studio-v1.8-legacy`).
- Keep heavy SPA views (`WorkflowView`, `PoseCameraModal`, etc.) `React.lazy`-loaded to preserve cold-start memory budgets; use relative asset/API URLs (`studio-api-base`) for reverse-proxy `root_path` support; dispose Three.js/R3F resources and call `forceContextLoss()` when closing the 3D Pose modal.
- Respect L1/L2/L3 plugin integration and license boundaries (`plugins/wan2gp_studio/docs/INTEGRATION.md`): never import or copy code from plugins without a compatible license. Plugin Health is read-only diagnostic only (never auto-update plugin code).

### Platform, Encoding & Repo Hygiene Gotchas
- **PyTorch builds**: Recommended Python 3.11.14 + PyTorch 2.10 + CUDA 13.0/13.1 for RTX 20XX–50XX (Python 3.10.9 + PyTorch 2.7.1 + CUDA 12.6 for GTX 10XX). Avoid PyTorch 2.8.0 (System RAM leaks on model switch) and 2.9.0 (Conv3D VAE VRAM blowup).
- **Windows / UTF-8**: Write WanGP settings JSON as UTF-8 without BOM. Set `PYTHONIOENCODING=utf-8` (or `ensure_ascii=True`) when printing MCP/API events containing Unicode progress text on Windows consoles.
- **Licensing**: Core WanGP uses the WanGP Community License 2.0 (`LICENSE.txt`) and copyright header `# Copyright (c) <year> DeepBeepMeep - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)`. GPL code is not accepted; `plugins/wan2gp_studio/` is Apache-2.0.
- **Gitignore & test artifacts**: `.gitignore` ignores dotfiles (`.*`), root `/specs/` and `/tests/`, local configs (`wgp_config.json`, `plugins_local.json`, `envs.json`, `scripts/args.txt`), media/checkpoints, and third-party plugin folders. Running `plugins/wan2gp_studio/e2e/test_spa_generate.py` from the repo root creates an untracked `plugins/wan2gp_studio/docs/architecture/stage2-generate-e2e.png` — do not commit it unintentionally.

## Code Navigation & Key Documentation

Use the local **CodeGraph CLI** (`codegraph`, backed by `.codegraph/codegraph.db`) to navigate the codebase before falling back to text grep or reading large files like `wgp.py` (~1 MB):
- `codegraph explore "<query>"` — relevant symbols' source + call paths in one shot
- `codegraph query <search>` / `codegraph node [symbol|file]` — symbol lookup or file with dependents
- `codegraph callers <symbol>` / `codegraph callees <symbol>` / `codegraph impact <symbol>` / `codegraph affected [files...]`
- `codegraph context "<task>"` / `codegraph files` / `codegraph status`

*(Note: do not confuse this CLI with the `mcp__codegraph__*` MCP server, which is a different tool and may time out.)*

Use `docs/` to orient on core WanGP subsystems before making changes:

- `docs/OVERVIEW.md`, `docs/MODELS.md`, `docs/SETTINGS.md`, `docs/PROCESSING.md`, `docs/DEEPY.md`, `docs/WORKSPACES.md`, `docs/AUTHENTICATION.md` — Core WanGP subsystems, model/setting rules, and Deepy runtime.
- `docs/PLUGINS.md` — `WAN2GPPlugin` API, `register_web_app`, `app_url`/`fullscreen`, Deepy toolboxes/skills.
- `docs/API.md` & `docs/CLI.md` — `WanGPSession` API and headless CLI options.
- `docs/SPATIAL_UPSAMPLERS.md`, `docs/TEMPORAL_UPSAMPLERS.md`, `docs/AUDIO_PROCESSORS.md`, `docs/DLSS5.md` — Postprocessing and specialized plugin contracts.
- `wangp-agent/SKILL.md` — MCP tools, media-input prompt flags, and long-video window rules.
- `plugins/wan2gp_studio/docs/ARCHITECTURE.md` — Read the 2.1.0 / 2.0.0 blocks at the top and §11–§15 (note: §1–§10 are archived pre-2.0 vanilla UI docs).
- `plugins/wan2gp_studio/docs/INTEGRATION.md` & `plugins/wan2gp_studio/docs/TROUBLESHOOTING.md` — L1/L2/L3 integration matrix, SendTo handoff protocol, known failure modes.
- `plugins/wangp-studio/AGENTS.md` — Read only when working inside the separate third-party `plugins/wangp-studio/` (Studio Dev) plugin.
