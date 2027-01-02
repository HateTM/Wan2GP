## What system is used

The repo does not have a dedicated cross-cutting logging framework or shared `logging` utility package. The dominant pattern is the Python standard library `logging` module wired once at process entry, with each module calling `logging.getLogger(__name__)`. There is no central `setup_logging()` helper, no structured-log formatter shared across modules, and no file sink — output goes to stderr/stdout via handlers that the individual subprojects create for themselves.

Three distinct styles coexist:

1. **Root-configured stdlib logger** (majority of code). `wgp.py:29` runs `import logging; logging.basicConfig()` before importing any heavy library, so every subsequent `logging.getLogger(...)` call inherits the default WARNING-and-above console handler installed by `basicConfig`. Comment in the same line explains the intent: libraries that would configure INFO on their own should be left alone (explicit reference to MCP's server).
2. **Subproject-scoped loggers with custom formatters/handlers.** A small number of vendored/third-party-style packages bring their own configuration rather than joining the root logger:
   - `preprocessing/sam3/logger.py` defines a `ColoredFormatter` (level-keyed ANSI colors, format `%(levelname)s %(asctime)s %(process)d %(filename)s:%(lineno)4d: %(message)s`) plus `get_logger(name, level=logging.INFO)` that attaches a `StreamHandler`, sets `propagate = False`, and honors an external `LOG_LEVEL` environment variable (`DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL`).
   - `postprocessing/seedvr2/common/logger.py` exposes a two-line `get_logger(name: str)` that just returns `logging.getLogger(name)` (inherits from root).
   - `models/magi_human/upstream/inference/utils/logger.py` provides a class-based `get_logger` used by Magi upstream inference code.
   - `shared/prompt_enhancer/qwen3_5/__init__.py:9` lowers verbosity of a vendored lib by directly setting `logging.getLogger("fla.utils").setLevel(logging.ERROR)`.
3. **loguru used locally inside a few bundled model/preprocessor trees.** `requirements.txt` lists `loguru`, and it is imported inside `preprocessing/kokoro/*`, `models/TTS/fish_audio/tower.py`, `models/TTS/ace_step*/…`, and `models/hyvideo/vae/*`. Only one place configures it: `preprocessing/kokoro/__init__.py` calls `logger.remove()`, then `logger.add(sys.stderr, format=…, colorize=True, level="INFO")` and `logger.disable("kokoro")`. The other loguru call sites rely on its global default (stderr, DEBUG) because no other initialization was found in the repo.

## Key files

- `wgp.py` — single global `logging.basicConfig()` at import time (line 29); this is the only repo-wide logging initialization observed.
- `preprocessing/sam3/logger.py` — colored formatter + `get_logger()` honoring `LOG_LEVEL` env var; local to the SAM3 subtree.
- `postprocessing/seedvr2/common/logger.py` — minimal passthrough `get_logger`.
- `models/magi_human/upstream/inference/utils/logger.py` — class-based logger for Magi upstream.
- `preprocessing/kokoro/__init__.py` — the only loguru sink registration in the tree.
- `shared/mcp/server.py` — example of a named non-`__name__` logger (`logging.getLogger("wangp.mcp.timing")` at line 38) used for MCP timing events, plus a `logging.WARNING if elapsed >= 1 else DEBUG` severity choice at lines ~2403/2464.
- `plugins/wan2gp_studio/*.py` (telemetry, sendto, plugin_health, graph/runner, etc.) — consistent `logging.getLogger(__name__)` + `%s`-style lazy formatting for warning paths.

## Architecture and conventions (observed)

- **No central logger factory.** Each module acquires a logger with `logging.getLogger(__name__)`; grep confirms this pattern is spread across `shared/**`, `plugins/wan2gp_studio/**`, `models/**`, `preprocessing/**`, and `postprocessing/**` (~102 files with at least one `logging.get*` call).
- **Single root configuration point.** Because `wgp.py` calls `basicConfig()` early, downstream modules generally do not add their own `FileHandler`/`configure(root)`; subprojects that need a distinct look (sam3, kokoro, magi) do so locally instead of mutating the root.
- **Log-level policy is per-subtree, not global.** There is no repository-wide `LOG_LEVEL` convention except the one implemented inside `preprocessing/sam3/logger.py` (which reads `os.environ["LOG_LEVEL"]`). The rest of the codebase relies on whatever level `basicConfig()` (default WARNING) leaves active and emits records accordingly.
- **Structured fields.** No JSON/structured logging was found in first-party code. Messages use printf-style lazy arguments (`logger.warning("... %s", exc)`) in shared/plugin layers (e.g. `plugins/wan2gp_studio/telemetry.py`, `graph/runner.py`, `plugin_health.py`, `sendto.py`) and f-strings elsewhere. Some subsystems expose plain-text sidecar logs (e.g. MCP `_TIMING_LOG = logging.getLogger("wangp.mcp.timing")`), not structured event streams.
- **Third-party noise suppression.** Where needed, third-party loggers are silenced by name (`logging.getLogger("fla.utils").setLevel(logging.ERROR)` in `shared/prompt_enhancer/qwen3_5/__init__.py`), rather than routed into WanGP's own format.

## Rules that are enforced/documented

- The comment beside `wgp.py:29` states that the process configures nothing beyond `basicConfig()` so that libraries which "configure INFO logging of their own (mcp's server)" can do so without interference — i.e., host code deliberately avoids overriding third-party logger levels globally.
- `preprocessing/sam3/logger.py` asserts (via `assert level in LOG_LEVELS`) that `LOG_LEVEL` must be one of `DEBUG/INFO/WARNING/ERROR/CRITICAL`; invalid values raise before any handler is attached.
- `preprocessing/kokoro/__init__.py` unconditionally removes loguru's default handler and installs exactly one stderr handler at `INFO` — a documented pattern for silencing/redirecting loguru within that package.

## Notes on scope

This card reflects what exists at the top of the tree. The many `upstream/` directories under `models/` (magi_human, ming_image, sensenova_u1) are vendored third-party code with their own logging choices; they were counted as evidence of *local* patterns but not treated as authoring conventions for WanGP itself.