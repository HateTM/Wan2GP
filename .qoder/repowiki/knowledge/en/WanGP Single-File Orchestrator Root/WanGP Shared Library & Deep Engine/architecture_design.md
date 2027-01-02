The package is organized by concern into flat sibling sub-packages plus ~80 top-level `shared/*.py` modules that glue them together.

- Runtime bootstrap: `shared/__init__.py` calls `triton_runtime.install_prebuilt_helper()` before any kernel import to install prebuilt helpers; `native_runtime.py` detects and injects `libstdc++.so.6` on Linux.
- Kernels (`kernels/`): Triton and native C/CUDA implementations for attention, MLP, LoRA, quantization (fp8/int8/nvfp4), GGUF rows, and specialized paths (fla, prism, sage2). Native builds live in `cpu_linear/`, `native_int8/`, `cpu_experts/` with per-subdir `build.py`. `dispatch.py`, `kernel_policy.py`, and `host_doorbell.py` select backend variants at runtime.
- Quant types (`qtypes/`): one file per tensor layout (gguf, bnb_nf4, nunchaku_rows, w4a8, nvfp4, prism, etc.), consumed by kernels via `routed_layout.py` / `routed_rows.py`.
- Model backends: `llm_engines/lmgp/` ships the internal LMGP inference stack (`engine/`, `layers/`, `models/`); `remote_llm/` provides adapters for Claude, Codex, OpenAPI/OpenCodeback; `steps_skipping/` implements spectrum-based step skipping.
- Prompt enhancement: `prompt_enhancer/` bundles Florence2, Inkling2, Qwen3.5 models and orchestration (`chaining.py`, `block_draft.py`, `streaming.py`).
- Deep engine & WebUI: `deepy/` is the application runtime — `controller.py`, `service.py`, `runtime.py`, `scheduler.py`, `gradio_ui.py`, and extensive `settings/` + `skills/` directories define tasks and skill packs; `deepy/web/` is the frontend SPA served alongside.
- Gradio UI layer: `gradio/` contains custom components (`hierarchy_selector/`, `wangp_image_editor/`) plus many small components (`gallery*.py`, `prompt_layout.py`, `model_selector_toolbar.py`) and JS/CSS assets attached via Gradio's component template system.
- Apps framework: `apps/` defines reusable bundled web apps under `templates/` (blank, canvas-2d, phaser-game, three-game, etc.) with a shared `runtime/wangp-app.js` and a local importmap (`apps/lib/importmap.json`) bundling Three, Phaser, Tone, Tween.
- Mesh3D & VAE helpers: `mesh3d/` (GLB/raster/splat rendering), `image_vae/` (LIVEVAE, tiling), `tinyvae/` (Taeh3/Taesd/taehv decoders).
- MCP bridge: `mcp/` exposes plugins as MCP tools, resources, workspaces, and skills.
- Utils: a large flat namespace (`utils/`) covering audio/video IO, gallery storage, model loading, downloads, prompt parsing, media control, workspace storage, and other cross-cutting helpers.
- Top-level glue modules: `attention.py`, `sol_core.py`, `sparge_core.py`, `spas_sage_attn_core.py`, `kv_buffers.py`, `lora_mapper.py`, `magic_mask.py`, `match_archi.py`, `ffmpeg_setup.py`, `cli_args.py`, `api.py` (in-process generation API) tie kernels, quant types, and backends together for callers outside this module.

Dependency direction is inward-only: high-level `deepy` and `api.py` compose lower layers (`kernels`, `qtypes`, `llm_engines`, `utils`); lower layers never import `deepy` or `gradio`.