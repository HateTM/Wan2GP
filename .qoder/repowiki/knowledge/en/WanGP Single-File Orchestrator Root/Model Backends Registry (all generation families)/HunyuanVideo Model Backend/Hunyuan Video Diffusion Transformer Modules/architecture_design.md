Layered module package exposing a single entry point `load_model` in `__init__.py`, which instantiates `HYVideoDiffusionTransformer` from `models.py` using a config registry (`HUNYUAN_VIDEO_CONFIG`) plus factor kwargs.

Internal layering (each concern isolated in its own file):
- Core model composition: `models.py` defines `MMDoubleStreamBlock`, `SingleStreamBlock`, and the top-level `HYVideoDiffusionTransformer` that stacks these blocks with conditioning and up-/down-sampling.
- Attention: `attenion.py` provides `attention`, `parallel_attention`, and `get_cu_seqlens`; rotation embeddings come from `posemb_layers.py`.
- MLP family: `mlp_layers.py` (`MLP`, `MLPEmbedder`, `FinalLayer`).
- Modulation: `modulate_layers.py` (`ModulateDiT`, `modulate`, gating helpers) used by both stream blocks for text/image conditioning.
- Normalization & activation factory: `norm_layers.py`/`activation_layers.py` expose `get_norm_layer`/`get_activation_layer` so models select RMS/LayerNorm and activations via string names.
- Embeddings: `embed_layers.py` (`TimestepEmbedder`, `PatchEmbed`, `TextProjection`, `VisionProjection`); positional encoding in `posemb_layers.py`.
- Auxiliary pathways: `token_refiner.py` (`SingleTokenRefiner`) for text-side refinement; `audio_adapters.py` (`AudioProjNet2`, `PerceiverAttentionCA`) for audio-conditioned branches; `upsample.py` for temporal/spatial up/downsampling; `utils.py` for shared helpers.
- Placing/offloading: `placement.py` integrates `mmgp.offload`/`runtime` to place sub-modules onto different devices during forward pass.

Dependency direction is one-way inward: `models.py` imports all leaf modules; leaf modules never import each other (except `token_refiner.py` importing `models.py`'s `attention`), avoiding cycles. Cross-package dependencies are limited to `diffusers` base classes, `einops`, `torch`, `mmgp` for offloading, and sibling packages (`..text_encoder.byT5`, `shared.attention`).