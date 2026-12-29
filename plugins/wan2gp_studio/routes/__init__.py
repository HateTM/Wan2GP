# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""FastAPI route registration package for WanGP Cockpit."""
from __future__ import annotations

from fastapi import FastAPI

from ..runtime import StudioRuntime
from .graphs import register_graph_routes
from .jobs import register_job_routes
from .media import register_media_routes
from .models import register_model_routes
from .scene_studio import register_scene_studio_routes
from .sendto import register_sendto_routes
from .system import register_system_routes


def register_all_routes(app: FastAPI, rt: StudioRuntime) -> None:
    """Register every Cockpit API and SPA route group onto ``app``."""
    register_system_routes(app, rt)
    register_model_routes(app, rt)
    register_media_routes(app, rt)
    register_sendto_routes(app, rt)
    register_job_routes(app, rt)
    register_graph_routes(app, rt)
    register_scene_studio_routes(app, rt)


__all__ = [
    "register_all_routes",
    "register_graph_routes",
    "register_job_routes",
    "register_media_routes",
    "register_model_routes",
    "register_scene_studio_routes",
    "register_sendto_routes",
    "register_system_routes",
]
