# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Discovery of WanGP's control-guide preprocessors (DWPose, depth, canny, ...) and their weights.

WanGP applies them to control guides inside the generation pipeline, through the model's control
video setting, so they are reported with their weight status only: the graph engine lists them and
does not run them.
"""
from __future__ import annotations

import sys
from typing import Any

from . import host

#: ``process_type`` ids handled by ``preprocessing.processors.get_preprocessor`` that a control guide can use.
#: (raw / identity need no weights, inpaint is a colour fill, face and bbox belong to specific models.)
GUIDE_PREPROCESSORS: tuple[tuple[str, str], ...] = (
    ("pose", "Open Pose"),
    ("depth", "Depth Mask"),
    ("canny", "Canny Edges"),
    ("scribble", "Shapes"),
    ("flow", "Flow Map"),
    ("gray", "Gray Levels"),
)
GUIDE_MEDIA = ("video", "image")


def _labels() -> dict[str, str]:
    labels = {kind: fallback for kind, fallback in GUIDE_PREPROCESSORS}
    names = getattr(sys.modules.get("wgp"), "processes_names", None)  # the host's display names
    if isinstance(names, dict):
        for kind in labels:
            labels[kind] = str(names.get(kind) or labels[kind])
    return labels


def collect_preprocessors() -> tuple[list[dict[str, Any]], list[str]]:
    """Every guide preprocessor with the status of the weights it needs; nothing is downloaded."""
    if not host.host_loaded():
        return [], []
    try:
        from preprocessing.processors import query_preprocessor_download_def  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return [], [f"preprocessors: {type(exc).__name__}: {exc}"]
    config = getattr(sys.modules.get("wgp"), "server_config", None)
    entries: list[dict[str, Any]] = []
    errors: list[str] = []
    for kind, label in _labels().items():
        try:
            download_def = query_preprocessor_download_def(kind, config if isinstance(config, dict) else {})
            missing = host.missing_weight_files(download_def) if download_def else []
            status = "not_required" if not download_def else "missing" if missing else "installed"
        except Exception as exc:  # noqa: BLE001 - one preprocessor's assets must not hide the others
            errors.append(f"preprocessor {kind}: {type(exc).__name__}: {exc}")
            missing, status = [], "unknown"
        entries.append({
            "id": kind,
            "label": label,
            "media": list(GUIDE_MEDIA),
            "generation_only": True,
            "weights": {"status": status, "missing": missing},
        })
    return entries, errors
