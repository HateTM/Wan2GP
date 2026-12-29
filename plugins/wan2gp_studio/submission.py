# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Normalize WanGP prompt-mode settings for single-task Cockpit submissions."""
from __future__ import annotations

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
