# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Normalize WanGP prompt-mode settings for single-task Cockpit submissions."""
from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from typing import Any

# Modes that split one prompt into separate generation queue tasks. WanGP rejects
# them when a single task is submitted (Cockpit submits one task per job/node).
_SEPARATE_TASK_MODES = {"G", "PG", "P", "0"}


def _prompt_mode_key(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return {0: "G", 1: "W", 2: "FG"}.get(value)
    if isinstance(value, str):
        mode = value.strip().upper()
        return {"": "FG", "P": "PG", "0": "G", "1": "W", "2": "FG"}.get(mode, mode)
    return None


def normalize_submission_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Collapse queue-splitting prompt modes into one full prompt (``FG``).

    The Cockpit prompt field describes one generation. Explicit sliding-window
    modes (``W``/``PW``) and full-prompt mode are preserved.
    """
    if "multi_prompts_gen_type" not in settings:
        return settings
    raw = settings.get("multi_prompts_gen_type")
    key = _prompt_mode_key(raw)
    if key in _SEPARATE_TASK_MODES or (key is None and raw is None):
        return {**settings, "multi_prompts_gen_type": "FG"}
    return settings


def engine_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Keep editor state in Cockpit history, outside the strict WanGP task schema."""
    return {key: value for key, value in settings.items()
            if key not in {"studio_pose_camera", "sceneMeta"}}


def vace_work_dir(state_dir: str | Path) -> Path:
    """Controlled temporary workspace for derived VACE guides under studio state."""
    return Path(state_dir) / "tmp" / "vace"


def cleanup_vace_work_dir(path: Path) -> None:
    """Remove orphaned guide folders left by an earlier studio process."""
    if not path.is_dir():
        return
    for child in path.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child, ignore_errors=True)
        else:
            child.unlink(missing_ok=True)


def _video_guides_shown(model_def: dict[str, Any], image_mode: Any) -> bool:
    """Mirror WanGP's video_guides_shown(): video mode expects a video control input."""
    if image_mode in (0, "0", False, None):
        return True
    return bool(model_def.get("image_outputs") and model_def.get("reference_video_enabled"))


def _is_vace_model(task: dict[str, Any], model_def: dict[str, Any] | None) -> bool:
    if isinstance(model_def, dict):
        markers = [model_def.get("architecture"), model_def.get("base_model_type")]
        modules = model_def.get("modules")
        if isinstance(modules, (list, tuple, str)):
            markers.extend([modules] if isinstance(modules, str) else modules)
        text = " ".join(str(item) for item in markers if item is not None).lower()
        if text.strip():
            return "vace" in text
    return str(task.get("model_type", "")).lower().startswith("vace_")


def needs_vace_video_guide(task: dict[str, Any], model_def: dict[str, Any] | None) -> bool:
    if not _is_vace_model(task, model_def):
        return False
    metadata = model_def if isinstance(model_def, dict) else {}
    return _video_guides_shown(metadata, task.get("image_mode", 0))


def prepare_engine_task(
    settings: dict[str, Any],
    resources: ExitStack,
    *,
    model_def: dict[str, Any] | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Turn a static VACE pose into a video guide for video-mode validation."""
    task = engine_settings(settings)
    if not (needs_vace_video_guide(task, model_def) and task.get("image_guide")
            and "V" in str(task.get("video_prompt_type", ""))
            and isinstance(settings.get("studio_pose_camera"), dict)):
        return task
    if task.get("video_guide"):
        raise ValueError("Choose either a pose map or an existing VACE control video.")
    from PIL import Image
    from .graph.media_ops import _ffmpeg_run

    frames = int(task.get("video_length", 81))
    if not 1 <= frames <= 1025:
        raise ValueError("Invalid VACE pose duration")
    parent = Path(work_dir) if work_dir is not None else None
    if parent is not None:
        parent.mkdir(parents=True, exist_ok=True)
    folder = Path(resources.enter_context(
        TemporaryDirectory(prefix="guide-", dir=str(parent) if parent else None,
                           ignore_cleanup_errors=True)
    ))
    source = Path(task.pop("image_guide"))
    if not source.is_file() or source.stat().st_size > 32 << 20:
        raise ValueError("Missing or oversized VACE pose map")
    with Image.open(source, formats=["PNG", "JPEG", "WEBP"]) as image:
        if image.width * image.height > 16777216 or getattr(image, "is_animated", False):
            raise ValueError("Invalid VACE pose map")
        image.convert("RGB").save(folder / "map.png")
    fps = str(task.get("force_fps") or "")
    if not fps.isdecimal() or not 1 <= int(fps) <= 120:
        fps = "16"
    from .pose_targets import patch_video_prompt_type
    task["video_prompt_type"] = patch_video_prompt_type(task.get("video_prompt_type"), "V")
    task["video_guide"] = _ffmpeg_run([
        "-loop", "1", "-framerate", fps, "-i", str(folder / "map.png"),
        "-frames:v", str(frames), "-an", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-crf", "10",
        "-pix_fmt", "yuv420p",
    ], folder / "guide.mp4")
    return task
