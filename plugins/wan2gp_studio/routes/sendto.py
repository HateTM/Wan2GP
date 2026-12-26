# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""SendTo hand-off routes between Cockpit and host WanGP plugins."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request

from ..runtime import StudioRuntime
from ..sendto import SendToError


def register_sendto_routes(app: FastAPI, rt: StudioRuntime) -> None:
    @app.get("/api/sendto/targets")
    def sendto_targets():
        return {
            "targets": rt.plugin._sendto.targets(),
            "bridge": bool(rt.plugin._sendto_bridge_installed),
        }

    @app.post("/api/media/{media_id}/sendto")
    async def sendto_media(media_id: str, request: Request):
        rt.media_index.refresh()
        entry = rt.media_index.get(media_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Media item not found.")
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        plugin_id = str(payload.get("plugin") or "").strip()
        slot = str(payload.get("slot") or "").strip()
        try:
            if not plugin_id:
                manifests = rt.plugin._sendto.manifests()
                if len(manifests) != 1:
                    raise SendToError(
                        400,
                        "Choose the plugin this frame goes to.",
                        extra={"plugins": sorted(manifests)},
                    )
                plugin_id = next(iter(manifests))
            handoff = rt.plugin._sendto.create(entry["path"], entry["kind"], plugin_id, slot)
        except SendToError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.payload()) from exc
        return {
            "handoff_id": handoff.handoff_id,
            "url": f"/?studio_sendto={handoff.handoff_id}",
            "bridge": bool(rt.plugin._sendto_bridge_installed),
            "handoff": handoff.as_dict(include_path=False),
        }

    @app.get("/api/sendto/{handoff_id}")
    def sendto_status(handoff_id: str):
        payload: dict = {"status": rt.plugin._sendto.status(handoff_id)}
        delivery = rt.plugin._sendto.delivery(handoff_id)
        if delivery is not None:
            payload["delivery"] = delivery
        handoff = rt.plugin._sendto.peek(handoff_id)
        if handoff is not None:
            payload["handoff"] = handoff.as_dict(include_path=False)
        return payload
