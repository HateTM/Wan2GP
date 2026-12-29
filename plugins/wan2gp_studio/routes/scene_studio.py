# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""H3 Scene Studio native engine and saved-prompt routes."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from ..runtime import StudioRuntime
from ..scene_studio.enhance import EnhanceError, enhance_prompt, enhance_status
from ..scene_studio.service import (
    SceneStudioEngineError,
    add_history_entry,
    add_save,
    clear_history,
    clear_saves,
    delete_history_entry,
    delete_save,
    handle_action,
    list_history,
    list_saves,
    load_schema,
)


async def _json_object(request: Request) -> dict:
    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Тело запроса должно быть корректным JSON.") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Тело запроса должно быть JSON-объектом.")
    return payload


def register_scene_studio_routes(app: FastAPI, rt: StudioRuntime) -> None:
    from .pose_library import register_pose_library
    register_pose_library(app, rt)

    @app.get("/api/scene-studio/schema")
    def scene_studio_schema(lang: str = "ru"):
        normalized = str(lang or "ru").lower()
        if normalized not in {"ru", "en"}:
            raise HTTPException(status_code=400, detail="Поддерживаются только языки ru и en.")
        return load_schema(normalized)

    @app.get("/api/scene-studio/enhance/status")
    def scene_studio_enhance_status():
        return enhance_status(rt)

    @app.post("/api/scene-studio/enhance")
    async def scene_studio_enhance(request: Request):
        payload = await _json_object(request)
        try:
            return await run_in_threadpool(enhance_prompt, rt, payload)
        except EnhanceError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    @app.post("/api/scene-studio/action")
    async def scene_studio_action(request: Request):
        payload = await _json_object(request)
        try:
            return handle_action(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except SceneStudioEngineError as exc:
            raise HTTPException(status_code=500, detail=f"Ошибка движка Scene Studio: {exc}") from exc

    @app.get("/api/scene-studio/saves")
    def scene_studio_saves():
        return {"saves": list_saves(rt)}

    @app.post("/api/scene-studio/saves")
    async def scene_studio_save(request: Request):
        payload = await _json_object(request)
        try:
            return add_save(rt, payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/scene-studio/saves/clear")
    def scene_studio_clear_saves():
        return {"saves": clear_saves(rt)}

    @app.delete("/api/scene-studio/saves")
    def scene_studio_clear_saves_delete():
        return {"saves": clear_saves(rt)}

    @app.delete("/api/scene-studio/saves/{save_id}")
    def scene_studio_delete_save(save_id: str):
        return {"saves": delete_save(rt, save_id)}

    @app.get("/api/scene-studio/history")
    def scene_studio_history():
        return {"history": list_history(rt)}

    @app.post("/api/scene-studio/history")
    async def scene_studio_add_history(request: Request):
        payload = await _json_object(request)
        try:
            return add_history_entry(rt, payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/scene-studio/history/{entry_id}")
    def scene_studio_delete_history(entry_id: str):
        return {"history": delete_history_entry(rt, entry_id)}

    @app.delete("/api/scene-studio/history")
    def scene_studio_clear_history():
        return {"history": clear_history(rt)}
