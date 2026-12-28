# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Model catalog, detail, schema, and preset settings routes."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException

from ..graph.native_settings import build_native_settings, build_resolution_choices
from ..pose_targets import pose_control_note_for_model, pose_targets_for_model
from ..runtime import StudioRuntime


def register_model_routes(app: FastAPI, rt: StudioRuntime) -> None:
    from ..bench import register
    register(app, rt)

    @app.post("/api/h3/preview")
    def h3_preview(settings: dict):
        from ..h3_optimizer import preview
        return preview(rt, settings)

    @app.get("/api/models")
    def list_models(
        q: str = "",
        family: str | None = None,
        inputs: str | None = None,
        output: str | None = None,
        availability: int = 0,
        limit: int = 300,
        offset: int = 0,
    ):
        session = rt.session_or_503()
        try:
            return session.list_model_metadata(
                include_availability=bool(availability),
                include_selection=False,
                query=q or None,
                family=family or None,
                inputs=inputs or None,
                main_output=output or None,
                limit=max(1, min(int(limit), 500)),
                offset=max(0, int(offset)),
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not read model catalog: {exc}") from exc

    @app.get("/api/models/summary")
    def models_summary():
        session = rt.session_or_503()
        try:
            records = session.list_model_metadata(include_availability=True, limit=1000)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not summarize the model catalog: {exc}") from exc

        def is_available(record: dict) -> bool:
            value = record.get("availability")
            if isinstance(value, bool):
                return value
            if isinstance(value, dict):
                status = str(value.get("status") or "").lower()
                if value.get("available") is True or value.get("ready") is True or status == "partial":
                    return True
                if status == "missing" or value.get("available") is False:
                    return False
            return False

        by_output: dict[str, dict[str, int]] = {}
        by_family: dict[str, dict[str, int]] = {}
        available = 0
        for record in records:
            outputs = record.get("outputs") or [record.get("main_output") or "other"]
            if not isinstance(outputs, list):
                outputs = [outputs]
            family = str(record.get("family_label") or record.get("family") or "other")
            if is_available(record):
                available += 1
            for output in outputs:
                key = str(output or "other")
                bucket = by_output.setdefault(key, {"total": 0, "available": 0})
                bucket["total"] += 1
                if is_available(record):
                    bucket["available"] += 1
            family_bucket = by_family.setdefault(family, {"total": 0, "available": 0})
            family_bucket["total"] += 1
            if is_available(record):
                family_bucket["available"] += 1
        return {
            "total": len(records),
            "available": available,
            "unavailable": len(records) - available,
            "by_output": by_output,
            "by_family": by_family,
        }

    @app.get("/api/models/{model_type}")
    def get_model(model_type: str):
        session = rt.session_or_503()
        try:
            model_def = session.get_model_def(model_type)
            if model_def is None:
                raise HTTPException(status_code=404, detail=f"Unknown model_type: {model_type}")
            try:
                presets = session.get_model_settings(model_type, include_selection=True)
            except Exception as exc:
                presets = {"error": str(exc), "settings": []}
            try:
                loras = session.list_loras(model_type)
            except Exception as exc:
                loras = {"error": str(exc)}
            metadata_records = session.list_model_metadata(
                include_availability=True,
                model_type=model_type,
                limit=1,
            )
            metadata = metadata_records[0] if metadata_records else session.get_model_metadata(model_type)
            if metadata is not None:
                metadata.update(session.get_model_selection_metadata(model_type))
            defaults = session.get_default_settings(model_type)
            try:
                native_settings = build_native_settings(model_def)
            except Exception:
                native_settings = []
            resolution_choices = build_resolution_choices(
                getattr(rt.plugin, "get_resolution_choices", None),
                defaults.get("resolution") if isinstance(defaults, dict) else None,
                model_def,
            )
            try:
                pose_targets = pose_targets_for_model(model_def, metadata)
                pose_control_note = pose_control_note_for_model(model_def, pose_targets)
            except Exception:
                pose_targets = []
                pose_control_note = ""
            return {
                "model": model_def,
                "metadata": metadata,
                "schema": session.get_model_schema(model_type),
                "defaults": defaults,
                "native_settings": native_settings,
                "resolution_choices": resolution_choices,
                "pose_targets": pose_targets,
                "pose_control_note": pose_control_note,
                "presets": presets,
                "loras": loras,
            }
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not inspect model {model_type}: {exc}") from exc

    @app.get("/api/models/{model_type}/settings")
    def get_model_setting(model_type: str, setting_id: str):
        session = rt.session_or_503()
        try:
            selected = session.get_model_settings(
                model_type,
                setting_id=setting_id,
                include_selection=True,
            )
            settings = selected.get("content")
            if not isinstance(settings, dict):
                raise HTTPException(status_code=422, detail="The selected preset does not contain a settings object.")
            settings.setdefault("model_type", model_type)
            return session.merge_settings_with_defaults(settings)
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Could not load model settings: {exc}") from exc
