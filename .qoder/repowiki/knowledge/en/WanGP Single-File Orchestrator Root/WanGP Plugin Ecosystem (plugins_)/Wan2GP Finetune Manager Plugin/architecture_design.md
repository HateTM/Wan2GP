Packaged as a `shared.utils.plugins.WAN2GPPlugin` app (`plugin_info.json` type `app`, version 4.0.1) driven by a single large Gradio UI in `plugin.py`. Internal modules form a clean internal dependency layer:
- `fm_assets.py` — pure asset inventory logic (weights extensions, role specs, subfolder resolution); explicitly no Wan2GP/Gradio imports so validation and downloads stay consistent.
- `fm_security.py` — hardened URL policy for every network request: blocks local/hostile hostnames, limits redirects, enforces MAX_JSON_BYTES / MAX_DOWNLOAD_BYTES caps and SafeRequest wrappers around urllib requests.
- `fm_pack.py` — packaging helpers for registry archives published to HF Spaces.
- `hf_space/` — static assets for the HF Space demo (`index.html`, `families.json`, `index.json`).
- `tools/build_adult_registry.py` and `publish_adult_space.py` — CLI scripts to build/adult registry artifacts under `tools/adult_registry/pack/`.
- `scripts/fix_registry_loras.py` — maintenance utility for loRA references.
- `config.json` / `config.example.json` — registry token, CivitAI site, NSFW toggle, API key.
- `tests/` covers asset parsing, packing, and security policy; `user-guide.html` documents UX. Plugin validates incoming JSON before applying it via `_validate_finetune_data` and sanitizes model ids through `_sanitize_fin_id`/`_safe_model_ref` to prevent path escapes.