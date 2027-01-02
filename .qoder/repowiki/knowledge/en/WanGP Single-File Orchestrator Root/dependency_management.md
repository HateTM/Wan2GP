## What system/approach is used

WanGP is a multi-language repository that manages three distinct dependency surfaces:

- **Python (main application)** — declared in `requirements.txt` at the repo root; installed via `pip` or `uv pip`. Per-environment installs are driven by the `EnvsManager` class in `setup.py`, which emits environment-specific install commands (`uv pip install --index-strategy unsafe-best-match --python <interpreter>` for `uv`, otherwise `python -m pip install`).
- **Python (mmgp submodule)** — a separate distributable package with its own `mmgp/pyproject.toml` declaring name `mmgp`, version `4.3.0`, `requires-python = ">=3.10"`, and pinned core deps (`torch >= 2.1.0`, `optimum-quanto`, `accelerate`, `safetensors`, `psutil`). It builds via `setuptools.build_meta`.
- **Node / Tauri (manager desktop app)** — a single `manager/package.json` with `@tauri-apps/cli@2.12.4` under `devDependencies`; no `package-lock.json` is committed — only `node_modules` inside `manager/node_modules` and plugin trees are present.
- **Docker** — installs CUDA/Ubuntu apt packages directly, pins PyTorch nightly+cu128 wheels explicitly via `--index-url https://download.pytorch.org/whl/cu128`, then `pip install -r requirements.txt`, then installs `SageAttention` from git after patching its `setup.py` to fix GPU compute capability detection.

There is **no `go.mod`**, **no `uv.lock`**, and **no `pyproject.toml` at the repo root**. Dependencies are resolved primarily from PyPI plus explicit URLs; there is no private registry configured anywhere outside per-project PyTorch/Git indices.

## Key files and packages

| File | Role |
| --- | --- |
| `requirements.txt` | Canonical list of runtime Python dependencies; contains exact pins (`gradio==5.29.0`, `diffusers==0.36.0`, `transformers==4.54.0`, `numpy==2.1.2`, `librosa==0.11.0`, `openai-whisper==20250625`, `mcp==1.30.0`) and conditional extras (`decord` on `win32`, branch specifiers for `scikit-image` by `python_version`). |
| `mmgp/pyproject.toml` | Package manifest for the bundled mmgp runtime: `name = "mmgp"`, `version = "4.3.0"`, `requires-python = ">=3.10"`, dependency list, and `package-data` bundling of prebuilt allocator libs (`allocator/*.cpp`, `*.dll`, `*.so`). |
| `setup.py` | Installer + `EnvsManager` supporting env types `uv`, `venv`, `conda`, `none`; reads `setup_config.json`; records active env in `envs.json`. Emits install commands including `uv pip install --index-strategy unsafe-best-match`. |
| `Dockerfile` | Docker-layered dep install; pins PyTorch/Torchvision/Torchaudio matching the base image CUDA (`torch==2.10.0+cu128 ... --index-url https://download.pytorch.org/whl/cu128`). |
| `entrypoint.sh` | Runtime launcher that activates the managed environment before starting WanGP. |
| `manager/package.json` | Tauri 2 frontend manifest — `scripts.tauri` / `build` / `build:installer` / `build:appimage`; `devDependencies` only `@tauri-apps/cli@2.12.4`. |
| `plugins/*/frontend/package.json` | Independent per-plugin frontend manifests (e.g. `plugins/wan2gp_studio/frontend/package.json`). No lockfiles are checked in alongside them. |
| `env_uv/` | A committed venv snapshot (pre-built environment tree) used when installing with the `uv` option. |

## Architecture and conventions

- **Single root manifest**: all application dependencies flow through `requirements.txt`. Sub-packages do not re-declare the same scope — `mmgp/pyproject.toml` only lists *runtime* deps for the standalone mmgp distribution.
- **Exact-pinning convention**: most top-level deps use `==` pins; range operators appear only where compatibility spans versions (`>=0.20.3`, `>=1.1.1`, `>=0.26.0`, `>=2.1.0`, `>=3.6`). Comments document reason for each pin (e.g. `# 4.53.1`, `# Fix native crashes...`, `# scikit-image 0.26 dropped Python 3.10 support.`).
- **Platform branches in requirements**: uses PEP 508 environment markers (`; sys_platform == "win32"`, `; python_version >= "3.11"`) rather than separate requirement files.
- **Non-PyPI sources accepted**: dependencies can be sourced from direct URLs or git repositories, e.g. `decord @ https://github.com/deepbeepmeep/kernels/releases/download/decord/decord-0.6.0%2Bwheeltag-py3-none-manylinux2010_x86_64.whl ; sys_platform == "linux"`, `chumpy @ https://github.com/deepbeepmeep/chumpy/releases/download/v0.71/...`, `smplfitter @ https://github.com/deepbeepmeep/smplfitter/releases/download/...`. `SageAttention` is cloned from GitHub in Docker and installed in-place.
- **Vendoring is ad-hoc**: a comment in `requirements.txt` notes Flax/Linen is kept out of pip because it brings `orbax-checkpoint`, and says Flax is vendored manually under `postprocessing/prismaudio/vendor/flax`. Some wheels (decord) are fetched from a release host instead of PyPI to sidestep broken metadata.
- **Index strategies**: `setup.py` passes `--index-strategy unsafe-best-match` to `uv pip install`, indicating intentional override of normal resolution priority. `Dockerfile` pins PyTorch wheels via `--index-url https://download.pytorch.org/whl/cu128` to match the NVIDIA CUDA base image.
- **Lockfiles absent**: `uv.lock`, `poetry.lock`, and `package-lock.json` do **not** exist at the root or in the manager plugin tree. Install reproducibility relies on the pinned `requirements.txt` entries and the committed `env_uv/` directory plus `plugins/*/frontend/node_modules` snapshots.
- **Env abstraction**: `EnvsManager` in `setup.py` keeps track of environments (`active`, `envs` map, `ENVS_FILE="envs.json"`) and supports creating/removing/switching between `uv`, `venv`, `conda`, and `none` types. Configuration lives in `setup_config.json` (`CONFIG_PATH`).

## Conventions and constraints observed

- Dependencies are added/edited centrally in `requirements.txt`; adding a new Python dependency without updating `requirements.txt` will not propagate into the `uv`/`venv`/`conda` installer flows.
- When a dependency needs more than a plain PyPI install, append it using PEP 508 inline URL/git syntax and, if platform-dependent, an environment marker — see `decord`, `chumpy`, `smplfitter`, and `scikit-image` variants.
- Version comments accompany non-obvious pins (e.g. `transformers==4.54.0 #4.53.1`, `peft==0.17.1 # 0.15.0`, `# scikit-image 0.26 dropped Python 3.10 support`) — these act as human-maintained change justification.
- For distributions that need CUDA-specific wheels, the Dockerfile keeps the CUDA minor version (`cu128`) consistent across the `FROM nvidia/cuda:12.8.1-cudnn-devel-ubuntu22.04` image tag and the PyTorch index URL / `--index-url` flag; any change to one must mirror the other.
- The `mmgp` sub-package is independently versioned (`version = "4.3.0"` in `mmgp/pyproject.toml`) from the parent repo and declares a minimum `requires-python = ">=3.10"`.
- No global `.npmrc`, `pnpm-workspace.yaml`, `uv.toml`, or `.pypirc` governs registry/proxy behavior; all remote sources are explicit on the install command lines or in manifest entries.