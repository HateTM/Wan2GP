The package is split along two independent model families that both plug into WanGP via `vidu_s3_handler.py`:
- Editing (`editing_backbone.py`, `editing_refiner.py`, `vidu_s3_model.py`) implements a causal DiT backbone with rolling KV cache plus an FP32 latent upscaler refiner; it streams source frames through `shared.utils.live_stream` / `live_edit`, denoising one chunk at a time and feeding back the last decoded frame as prefix.
- Avatar (`avatar_model.py` + `avatar_backbone.py` / `avatar_audio.py` / `avatar_refiner.py` + mini variants `configs/*.json`) animates a portrait from driving audio using a DAC+wav2vec2 conditioner, a causal DiT backbone, and an optional student refiner; `avatar_loading` context managers and `avatar_options.resolve_files` swap in half-res backbone/slim adapters (NVFP4 / W4A8 / W4A4) without mutating the shared model definition.

Both families share:
- `rotary.py` (+ Triton kernel in `rotary_triton.py`) for video-aware RoPE used by every DiT block.
- `t5gemma_packed.py` routing per-caption packed attention through a shared `TextEncoderCache` and `shared.utils.layerwise_encoding.encode_together` so prompts are encoded once per layer group.
- `enhancer.py` plus `captions.build_caption` providing the same six-section caption template for both editing and avatar prompting.
- `infos.py` holding shared license text and help strings consumed by the handlers.

Config-driven: `configs/vidu_s3_*_mini.json` select which backbone/refiner adapter files to download/load; `avatar_options.py` resolves those file lists based on the current `avatar_loading()` context and `WANGP_AVATAR_PDD` env var.