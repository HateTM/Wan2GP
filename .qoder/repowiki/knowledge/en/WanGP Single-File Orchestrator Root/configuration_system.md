## What system is used

WanGP has no external configuration framework (no `.yaml`, no `python-dotenv`, no pydantic-settings). Runtime configuration is **JSON files plus Python module-level constants**, accessed through one small persistence layer (`shared/utils/config_store.py`) and read/written via helpers scattered per subsystem. Installation-time choices come from a separate declarative catalog (`setup_config.json`).

## Key files and packages

- `wgp_config.json` — the single application-wide runtime state file. The filename constant `DEEPY_CONFIG_FILENAME = "wgp_config.json"` lives in `shared/deepy/config.py:179`. `_configured_runtime()` (same file, ~L905–925) resolves it as `[optional override] → Path.cwd() / DEEPY_CONFIG_FILENAME`, parses via `read_config`, and caches the dict into a module-global `_DEEPY_RUNTIME_CONFIG`.
- `shared/utils/config_store.py` — the only file-I/O primitive. Exposes `read_config`, `write_config`, `write_config_deferred`, `flush_pending_writes`, `update_config`, `config_snapshot`, guarded by a process-wide `threading.RLock` (`config_lock`). Writes go to a same-directory temp file and are swapped with `os.replace`, preceded by `os.fsync`; a per-path stat/text cache (`_written`) skips identical writes. `write_config_deferred` batches frequent updates on a daemon `threading.Timer` (`DEFERRED_WRITE_DELAY = 1.0`) and flushes at exit via `atexit.register`.
- `shared/deepy/config.py` — declares all Deepy/agent tunables as `*_KEY` string constants and paired defaults/allow-lists (e.g. `DEEPY_TYPE_*`, `DEEPY_RESERVED_RAM_*`, `DEEPY_CONTEXT_TOKENS_MIN/MAX/DEFAULT`, `DEEPY_MULTI_SESSION_CHOICES`). Also holds template-migration tables (`DEEPY_TEMPLATE_CONFIG_MIGRATIONS`) that rename old saved values onto new ones on load.
- `shared/config_groups.py` — encodes the *model-selection* configuration shape: four dropdown slots (`system_configs`, `system_configs2`, `system_configs3`, `configs`), reserved keys (`_id`, `_name`, `_default_label`, `_infos`, `_derived`), and the serializer that turns a selection string back into a per-group choice list. `get_config_ids` raises `ValueError` on invalid/duplicate IDs; `selected_model_configs` raises when a chosen ID is missing from the model definition.
- `defaults/*.json` — one small per-model default (model metadata, prompt, resolution, batch_size), e.g. `defaults/flux.json`. These are *model defaults*, not application config, but share the same JSON-file convention.
- `installation/catalog.py` + `setup_config.json` — install-time component matrix (Python versions × CUDA/ROCm/MPS × Triton × SageAttention × kernels), consumed by `setup.py` (`load_install_config(CONFIG_PATH)` where `CONFIG_PATH = "setup_config.json"`). `gpu_profiles` maps each GPU family to a concrete pick set.
- `desktop-config.json`, `plugins.json`, `ui_mode.json` — sibling top-level JSON files holding desktop-app prefs, plugin registry, and UI mode respectively.
- `mmgp/__init__.py` — process-wide runtime flags set via environment variables before any heavy import: `CUBLAS_WORKSPACE_CONFIG` (`setdefault`), `MMGP_CPU_OPS`, `MMGP_VIRTUAL_VRAM_GB` / `MMGP_VIRTUAL_RAM_GB`.

## Architecture and conventions

**Two-tier split.** Build/install-time configuration (`setup_config.json`) is fully declarative and validated by `installation/catalog.py`; runtime state (`wgp_config.json`) is an arbitrary JSON object whose schema is *not declared centrally* — instead every consumer reads its own key using a `config.get(KEY, DEFAULT)` pattern. Keys are defined once in the owning module (`deepy_*`, `llm_engines.*`, `prompt_enhancer_*`, …) as Python string constants next to their defaults.

**Centralized I/O, distributed readers.** All disk access goes through `config_store`; consumers never call `open()` directly. Deferred writes exist specifically because “the last selected model on every switch” is updated frequently (docstring comment on `write_config_deferred`), so background timer-based flushing avoids blocking callers.

**Secrets handled separately.** API tokens (`civitai_api_key`, `huggingface_token`) may be kept plaintext or moved into the OS credential manager; `SECRET_CONFIG_KEYS` groups `(value_key, secure_key, credential_id_key)` triples and `configured_secret()` transparently reads from either location. `prepare_secret_update` blanks the plaintext field when storing securely.

**Legacy migration is explicit.** Saved values that get renamed stay readable through lookup tables in `shared/deepy/config.py` (`DEEPY_TEMPLATE_CONFIG_MIGRATIONS`, `_DEEPY_DEFAULT_GEN_IMAGE_ALIASES`) rather than being rewritten automatically.

**Model-slot serialization is canonical.** `serialize_config_selection` always emits non-default choices in declaration order, so equivalent configurations collapse to one model cache key; `normalize_config_selection` applies this after parsing.

## Conventions and constraints

- Config group IDs must be plain strings without `,` or `=`; duplicates or malformed IDs raise `ValueError` in `get_config_ids` (`shared/config_groups.py`). This is enforced by code.
- Selecting an undefined config choice raises `ValueError(f"Config '{config_id}' is not defined in Model Definition file")` in `selected_model_configs`.
- Writes to `wgp_config.json` are atomic via temp file + `os.replace` (`config_store._write_text`); no partial JSON should reach readers.
- Frequent updates go through `write_config_deferred` so callbacks do not block on fsync; synchronous `write_config` / `read_config` first retire any pending write for the same path.
- Environment-variable overrides (`MMGP_*`, `CUBLAS_WORKSPACE_CONFIG`) are read once at `mmgp` import time to decide which optional submodules to install.