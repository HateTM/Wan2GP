# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Media gallery, detail, thumbnail, upload, file serving, and deletion routes."""
from __future__ import annotations

import os
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from starlette.concurrency import run_in_threadpool

from ..media_index import AUDIO_EXTENSIONS, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS, thumbnail_bytes
from ..runtime import MEDIA_MIME_TYPES, StudioRuntime, reserve_destination, safe_upload_name

_AUDIO_THUMBNAIL_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="384" viewBox="0 0 512 384">'
    '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#1d2540"/><stop offset="1" stop-color="#0e131c"/>'
    '</linearGradient></defs>'
    '<rect width="512" height="384" fill="url(#bg)"/>'
    '<text x="256" y="236" text-anchor="middle" font-family="system-ui, sans-serif" '
    'font-size="144" fill="#93a0b6" opacity="0.78">&#9834;</text>'
    '</svg>'
).encode("utf-8")


def register_media_routes(app: FastAPI, rt: StudioRuntime) -> None:
    @app.get("/api/media")
    def list_media(
        kind: str | None = None,
        q: str = "",
        sort: str = "date_desc",
        limit: int = 50,
        offset: int = 0,
    ):
        rt.media_index.refresh()
        return rt.media_index.query(kind=kind, q=q, sort=sort, limit=limit, offset=offset)

    @app.get("/api/media/roots")
    def media_roots(force: bool = False):
        rt.media_index.refresh(force=force)
        return rt.media_index.stats()

    @app.get("/api/media/{media_id}")
    def media_detail(media_id: str):
        rt.media_index.refresh()
        entry = rt.media_index.get(media_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Media item not found.")
        return rt.media_index.detail(entry)

    @app.get("/api/media/{media_id}/thumbnail")
    def media_thumbnail(media_id: str):
        rt.media_index.refresh()
        entry = rt.media_index.get(media_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Media item not found.")
        if entry.get("kind") == "audio":
            return Response(
                content=_AUDIO_THUMBNAIL_SVG,
                media_type="image/svg+xml",
                headers={"Cache-Control": "private, max-age=3600"},
            )
        try:
            data = thumbnail_bytes(entry["path"])
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Media file no longer exists.") from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not render thumbnail: {exc}") from exc
        if not data:
            raise HTTPException(status_code=404, detail="No thumbnail available for this item.")
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={"Cache-Control": "private, max-age=120"},
        )

    @app.delete("/api/media/{media_id}")
    def delete_media(media_id: str, confirm: bool = False):
        rt.media_index.refresh()
        entry = rt.media_index.get(media_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Media item not found.")
        if not confirm:
            raise HTTPException(status_code=400, detail="Deletion requires confirm=true.")
        try:
            rt.media_index.delete(media_id)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not delete the media file: {exc}") from exc
        return {"deleted": media_id, "name": entry["name"]}

    @app.post("/api/media/upload")
    async def upload_media(file: UploadFile = File(...)):
        extension = os.path.splitext(file.filename or "")[1].lower()
        if extension in IMAGE_EXTENSIONS:
            kind = "image"
        elif extension in VIDEO_EXTENSIONS:
            kind = "video"
        elif extension in AUDIO_EXTENSIONS:
            kind = "audio"
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported media type: {extension or 'unknown'}")
        config = getattr(rt.plugin, "server_config", None)
        if not isinstance(config, dict):
            config = {}
        folder_key = {"image": "image_save_path", "video": "save_path", "audio": "audio_save_path"}[kind]
        target_dir = config.get(folder_key) or config.get("save_path")
        if not isinstance(target_dir, str) or not target_dir.strip():
            raise HTTPException(status_code=500, detail="WanGP output folder is not configured.")
        target_dir = os.path.abspath(os.path.expanduser(target_dir.strip()))
        os.makedirs(target_dir, exist_ok=True)
        destination = await run_in_threadpool(
            reserve_destination, target_dir, safe_upload_name(file.filename or "", extension)
        )
        temp_path = os.path.join(target_dir, f".upload-{uuid.uuid4().hex}.tmp")
        written = 0
        handle = None
        replaced = False

        async def cleanup() -> None:
            if handle is not None:
                await run_in_threadpool(handle.close)
            if os.path.exists(temp_path):
                await run_in_threadpool(os.remove, temp_path)
            if not replaced and os.path.exists(destination):
                await run_in_threadpool(os.remove, destination)

        try:
            handle = await run_in_threadpool(open, temp_path, "wb")
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > rt.max_upload_bytes():
                    raise HTTPException(status_code=413, detail="File is larger than 512 MB")
                await run_in_threadpool(handle.write, chunk)
            await run_in_threadpool(handle.close)
            handle = None
            await run_in_threadpool(os.replace, temp_path, destination)
            replaced = True
        except HTTPException:
            await cleanup()
            raise
        except Exception as exc:
            await cleanup()
            raise HTTPException(status_code=500, detail=f"Could not store the uploaded file: {exc}") from exc
        entry = rt.media_index.index_file(destination)
        if entry is None:
            raise HTTPException(status_code=500, detail="Uploaded file was not indexed.")
        return {"item": rt.media_index.card(entry, include_path=True)}

    @app.get("/api/media/{media_id}/file")
    def media_file(media_id: str):
        rt.media_index.refresh()
        entry = rt.media_index.get(media_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Media item not found.")
        path = entry["path"]
        if not rt.media_index._inside_roots(path):
            raise HTTPException(status_code=403, detail="Media file is outside the indexed roots.")
        extension = os.path.splitext(path)[1].lower()
        media_type = MEDIA_MIME_TYPES.get(extension, "application/octet-stream")
        return FileResponse(
            path,
            media_type=media_type,
            filename=entry["name"],
            content_disposition_type="inline",
        )
