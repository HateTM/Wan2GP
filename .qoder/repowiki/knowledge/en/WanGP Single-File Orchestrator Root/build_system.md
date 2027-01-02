## What system is used

WanGP does not use a traditional compiled-artifact build. There is no Makefile, no `build.sh`, and no compiled binary output. Instead it ships a **self-installing Python host** whose "build" work happens at install time via a bespoke installer, plus a single Docker image for reproducible GPU environments.

- **Runtime entry point**: `wgp.py` (root-level) — a plain Python script started by `entrypoint.sh` (`exec su -p user -c "python3 wgp.py --listen $*"`). No packaging wrapper around it; the repo *is* the application root.
- **Installer / resolver**: `setup.py` + the `installation/` package (a full CLI built from modules like `plan.py`, `resolution.py`, `environments.py`, `transactions.py`, `catalog.py`, `kernel_wheels.py`). It creates journaled per-release environment directories and rolls back on failure.
- **Container image**: `Dockerfile` built on `nvidia/cuda:12.8.1-cudnn-devel-ubuntu22.04` with a parameterized `CUDA_ARCHITECTURES` build arg.
- **CI**: a single workflow `.github/workflows/manager-catalog.yml` — it does not build artifacts, it publishes a machine-readable *version catalog* consumed by the Manager desktop app.

## Key files

| File | Role |
|---|---|
| `setup.py` | CLI orchestrator; imports `installation.*`; drives env creation, config load, GPU probe. Not a setuptools dist — it's an interactive installer script. |
| `setup_config.json` | Declarative matrix of `components` (python/torch/triton/sage/sparge/flash/kernels variants) and `gpu_profiles` (GTX_10 … RTX_50, AMD, MPS). Each profile names which python/torch/triton/attention/kernel wheels to install. |
| `installation/` (~29 modules) | Planner/resolver/transaction engine. `catalog.py` loads `setup_config.json` and validates digests; `resolution.py` picks a profile; `environments.py` abstracts `uv`/`venv`/`conda`/`none` runners; `kernel_wheels.py` downloads prebuilt wheel URLs. |
| `requirements.txt` | Pinned runtime dependencies (diffusers 0.36.0, transformers 4.54.0, gradio 5.29.0, numpy 2.1.2, etc.). Several wheels are pulled from GitHub releases (`chumpy`, `smplfitter`, decord wheel) to sidestep sdist build issues. |
| `Dockerfile` | Ubuntu 22.04 + CUDA 12.8 dev base; pins torch 2.10.0+cu128 explicitly before installing `requirements.txt`; clones SageAttention from git and patches its `setup.py` inline via a heredoc so `TORCH_CUDA_ARCH_LIST` is honored instead of probing hardware. |
| `entrypoint.sh` | Runs extensive CUDA driver/runtime/device diagnostics then hands off to `python3 wgp.py --listen`. |
| `.github/workflows/manager-catalog.yml` | On push to `main` (or manual dispatch), runs `python -m installation.version_catalog --output ...` and pushes generated `index.json` + paginated pages to an orphan `manager-catalog` git branch (published as GH Pages). |
| `shared/version.json` | Single source of truth for the release string: `{"schema_version":1,"version":"24.10"}`. Referenced as `VERSION_FILE = "shared/version.json"` in `installation/version.py`. |

## Architecture & conventions

**Two-track model.** The container track (Dockerfile) installs a fixed stack (torch cu128, SageAttention from source). The host track (`setup.py` + `installation/`) resolves a profile from `setup_config.json` based on detected GPU class and platform, then creates an isolated venv under a release-scoped directory. Both tracks converge on the same `requirements.txt` for non-torch deps.

**Versioning is deliberately minimal.** One file, `shared/version.json`, holds `{"schema_version":1,"version":"..."}`. The Manager reads it via `installation/version.py::local_version`. There is no semver tagging scheme, no git-descriptor derivation in the code path inspected, and no changelog automation. `installation/version_catalog.py` enforces `MINIMUM_VERSION = "18.888"` when validating remote catalog payloads, so catalog entries older than that are rejected (enforced in code).

**Catalog-driven dependency selection.** `installation/catalog.py::kernel_variant(key, torch_key, python_key, amd_targets)` maps `(component, torch, python, platform)` to a concrete install command from `setup_config.json`. Commands are keyed `win` / `linux` dicts, e.g. the triton component uses separate `triton-windows` vs `triton` specifiers. Profiles set fields like `"attention": "sdpa"` on AMD/MPS to force a fallback attention backend.

**Atomic, journaled releases.** `installation/transactions.py`, `checkpoints.py`, `restart.py`, and `manager_worker.py` implement a lease-based update flow: new release directories are staged, activated atomically, and rolled back per-version on failure. `sources.py` rejects revisions missing both `wgp.py` and `setup_config.json` (`raise InstallError("invalid_source", ...)`) — this is enforced validation, not convention.

**CI publishing.** The only workflow triggers on `push` to `main` and `workflow_dispatch`. It generates a paginated build catalog into a separate `manager-catalog` branch using an orphan-commit strategy, guarded by `concurrency: wangp-manager-catalog` with `cancel-in-progress: false`. The catalog's `head` commit is used as a fetch stop-point so only new commits are re-indexed.

## Conventions and constraints

- **GPU architecture pinning is explicit.** Dockerfile defines `ARG CUDA_ARCHITECTURES="8.0;8.6"` and documents supported SM values (7.0 V100 → 12.0 Blackwell) with example `--build-arg CUDA_ARCHITECTURES="8.6"` invocations. Changing the base CUDA image requires a matching change to the pinned torch wheel index URL — called out in a Dockerfile comment.
- **Pinning policy.** Most heavy deps in `requirements.txt` are exact-pinned (`==`); ranges (`>=`) are reserved for lighter utils. A few packages intentionally pull wheels from GitHub releases with explicit `+cuXXX` local versions (SageAttention, Nunchaku, WGPKernels, GGUF kernels) rather than PyPI.
- **No standard build tooling.** No `pyproject.toml`, no `Makefile`, no `tox.ini`, no test-runner config found at repo root; verification is done by the installer's own probes (`runtime.py` prints `{"backend": ..., "torch": ..., "compute": "passed"}`).
- **Entry points are scripts, not console_scripts.** Both `wgp.py` and `setup.py` are invoked as `python3 <script>`; there is no registered package name being pip-installed from the repo itself.