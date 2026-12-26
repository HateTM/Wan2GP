# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Lazy bridges to WanGP's live processor registries and control preprocessors.

``postprocessing`` pulls in torch, diffusers and mmgp, and its registry modules are imported by more than
the WanGP host (Deepy's engine loads them too). What tells a running WanGP from a headless process (unit
tests, E2E harness, mock sessions) is whether any processor is *registered*: ``host_loaded()`` reads that
from the registry modules already in memory, so a headless process never imports anything for discovery.
"""
from __future__ import annotations

import sys
from typing import Any

#: Registry module and the function listing every handler it holds.
_REGISTRIES = (
    ("postprocessing.spatial_upsamplers", "upsampler_handlers"),
    ("postprocessing.temporal_upsamplers", "registered_temporal_upsamplers"),
    ("postprocessing.audio_processors", "processor_handlers"),
)


def registered_processors() -> int:
    """Processors WanGP has registered, without importing a registry that is not loaded yet."""
    count = 0
    for module_name, lister_name in _REGISTRIES:
        lister = getattr(sys.modules.get(module_name), lister_name, None)
        if callable(lister):
            try:
                count += len(lister())
            except Exception:  # noqa: BLE001 - an unreadable registry counts as empty
                pass
    return count


def host_loaded() -> bool:
    """True once WanGP has registered its processors (``wgp.py`` startup); False when headless."""
    return registered_processors() > 0


def postprocessing_catalog() -> Any:
    """``postprocessing.catalog``: WanGP's own discovery of the registered post-processors."""
    from postprocessing import catalog  # noqa: PLC0415 - heavy import, only after host_loaded()

    return catalog


def missing_weight_files(download_defs: Any) -> list[str]:
    """Checkpoint files of a WanGP download definition that are not on disk yet."""
    from shared.utils.download import download_def_missing_files  # noqa: PLC0415

    return list(download_def_missing_files(download_defs) or [])
