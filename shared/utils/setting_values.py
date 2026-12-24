# Copyright (c) 2026 DeepBeepMeep - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Readers for settings whose UI dropdown can report a display label instead of its value."""

_FALSE_VALUES = {"", "0", "false", "no", "off", "none"}
_FALSE_MARKERS = ("keep backgrounds",)


def choice_flag(value):
    """Return 0 or 1 for a two-option dropdown that may arrive as a label, a numeric string or a number."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return 1 if value > 0 else 0
    text = str(value or "").strip().lower()
    if text in _FALSE_VALUES:
        return 0
    if any(marker in text for marker in _FALSE_MARKERS):
        return 0
    return 1

def choice_value(choices, value):
    """Map a dropdown label back to its choice value; a value that is already valid is returned unchanged."""
    pairs = []
    for choice in choices or []:
        if isinstance(choice, (tuple, list)) and len(choice) == 2:
            pairs.append((choice[0], choice[1]))
        else:
            pairs.append((choice, choice))
    for _label, choice_value in pairs:
        if value == choice_value:
            return value
    for label, choice_value in pairs:
        if str(value) == str(label):
            return choice_value
    return value
