Two independent sub-packages sharing the same integration conventions (mmgp offload, WanGP family handlers).

- `models/lingbot_map2/` — Inference adaptation of Robbyant/lingbot-map-v2 (`LICENSE.txt`, `LICENSES/`).
  - `transformer.py` exposes `LingBotMap` with custom `Block`s, spatial/temporal RoPE tables (`spatial_table`, `temporal_axes`, `temporal_tables`) and a camera head built on `worldmirror` components.
  - `history.py` implements a ring-buffer KV cache (`StreamHistory`, `BlockBank`) backed by MMGP `runtime.state_ring`, per-block INT8 planes via `attention_kit.quantize_q8_into`, and special-token handling for camera poses.
  - `pipeline.py` is the entry point: it validates a config snapshot, loads weights through `accelerate.init_empty_weights` + `mmgp.offload.load_model_data` (with `QKV_SPLIT_MAP`), then orchestrates multi-view decode (PIL photos or FFmpeg video → resized/cropped tensors) into incremental transformer calls grouped by `arrival_groups` (prefix + 8-frame windows).
  - `settings.py` declares UI settings (`MAX_FRAMES`, `Max Points`, `Confidence`, `export_depth`) and static `INFOS` / `SPECIALITY` metadata consumed by the GUI.
  - `prepare_checkpoint.py` is a standalone utility; `history.py` also exposes `PREFIX=8`, `WINDOW=64`, `SPECIAL=5` used across modules.

- `models/hidream/` — Image/video generation family.
  - `hidream_handler.py` registers a `family_handler` exposing `query_model_def`, `query_supported_types` (`hidream_o1`, `hidream_o1_dev`), `query_family_maps`, `load_model` (delegates to `.hidream_main.model_factory`), `preview_latents`, and per-type default settings (`guidance_scale`, `num_inference_steps`, `sample_solver`). Model assets are declared via `_ASSET_FOLDER="hidream_o1"` plus a fixed file list downloaded from `DeepBeepMeep/HiDream`.
  - `hidream_main.py` adapts HuggingFace transformers: defines `HiDreamQwen3VLProcessor` (extends `Qwen2VLProcessor` with `<|boi_token|>` / `<|eor_token|>` … tokens) and helper loaders/tokenizers; contains quantization filename utilities (`_quantized_transformer_filename`, `save_quantized_transformer`) with `HIDREAM_QUANTO_BF16_EXCLUDE` rules.
  - `pipeline.py` holds the diffusion loop constants (`NOISE_SCALE`, `CONDITION_IMAGE_SIZE`, `PATCH_SIZE`, `DEFAULT_TIMESTEPS`) and builds T2I prompts with vision token grids; imports `FlowUniPCMultistepScheduler` from `fm_solvers_unipc.py` and `FlashFlowMatchEulerDiscreteScheduler` from `flash_scheduler.py`.
  - `qwen3_vl_configuration.py` / `qwen3_vl_transformers.py` patch HuggingFace registration so `Qwen3VLForConditionalGeneration` can be loaded; `prompt_enhancer.py` supplies `HIDREAM_PROMPT_ENHANCER_INSTRUCTIONS`; `utils.py` provides resolution helpers.

Dependency direction inside each package points outward to shared libraries (`mmgp.offload`, `shared.attention_kit`, `shared.kv_history`, `shared.utils.phase_progress`, `models.worldmirror.*`, `models.recon3d.*`) rather than between the two sub-packages.