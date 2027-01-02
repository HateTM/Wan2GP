The module is layered around four sub-packages under `models/` plus three entry points:

- Entry points in the package root: `pipeline.py` exposes `ChatterboxPipeline` as the thin API WanGP's model manager calls; it normalises prompts, language IDs, exaggeration/pace, then delegates to `mtl_tts.ChatterboxMultilingualTTS`. `tts.py` defines the English-only `ChatterboxTTS`; `vc.py` defines `ChatterboxVC`; `mtl_tts.py` defines the multi-language orchestration and the shared `SUPPORTED_LANGUAGES` map.
- Model layers (`models/`):
  - `s3gen/` — S3GEN codec decoder, flow-matching + matcha vocoder, f0 predictor, x-vector extractor, transformer building blocks, mel/utils helpers; loads from `s3gen.safetensors`.
  - `s3tokenizer/` — discrete audio tokeniser used by both T3 and S3GEN.
  - `t3/` — LLaMA-style conditioned text-to-speech backbone; inference hooks (`t3_hf_backend.py`, `alignment_stream_analyzer.py`) plug into HuggingFace streaming decoding; modules hold conditioning encoder and perceiver attention, with configs in `llama_configs.py` / `modules/t3_config.py`.
  - `voice_encoder/` — Mel spectrogram + embedding network (`VoiceEncoder`) producing speaker embeddings loaded from `ve.safetensors`.
  - `tokenizers/` — English/multilingual text tokeniser (`EnTokenizer` / `MTLTokenizer`).
  - `utils.py` — cross-cutting helpers.
- Dependency direction is strictly top-down: `ChatterboxPipeline` → `ChatterboxMultilingualTTS` → T3 + S3Gen + VoiceEncoder + Tokenizer; conditionals between components are bundled through the shared `Conditionals` dataclass (in `tts.py`).
- Weights are loaded via `safetensors.torch.load_file` from either a local checkpoint directory or `ResembleAI/chatterbox` on HuggingFace Hub; the pipeline forces `_model_dtype = torch.float32` on all sub-models.