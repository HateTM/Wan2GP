# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""System, SPA static serving, environment, license, telemetry, and plugin health routes."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

from ..plugin_health import host_wan2gp_version
from ..runtime import KNOWN_PLUGINS, StudioRuntime, render_spa_html


def _asset_file(root_dir: Path, rel_path: str) -> Path | None:
    candidate = (root_dir / rel_path).resolve()
    try:
        candidate.relative_to(root_dir.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def register_system_routes(app: FastAPI, rt: StudioRuntime) -> None:
    @app.get("/", include_in_schema=False)
    def index(request: Request):
        index_file = rt.spa_dir / "index.html"
        root_path = str(request.scope.get("root_path") or "").rstrip("/")
        api_base = f"{root_path}/api/"
        if not index_file.is_file():
            return HTMLResponse(
                "<!doctype html><html><body style='font-family:sans-serif;padding:32px;color:#e9eef8;background:#0b0e14'>"
                "<h2>WanGP Cockpit SPA is not built yet</h2>"
                "<p>Build it once with <code>cd plugins/wan2gp_studio/frontend &amp;&amp; npm ci &amp;&amp; npm run build</code>.</p>"
                "<p>Rollback tag before cutover: <code>studio-v1.8-legacy</code>.</p>"
                "</body></html>",
                status_code=503,
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(render_spa_html(index_file, api_base), headers={"Cache-Control": "no-store"})

    @app.get("/assets/{asset_path:path}", include_in_schema=False)
    def studio_static_asset(asset_path: str):
        found = _asset_file(rt.spa_assets_dir, asset_path)
        if found is None:
            raise HTTPException(status_code=404, detail="Asset not found")
        return FileResponse(found, headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/scene-studio.html", include_in_schema=False)
    def scene_studio_page():
        found = _asset_file(rt.spa_dir, "scene-studio.html")
        if found is None:
            raise HTTPException(status_code=404, detail="Scene Studio page is not built")
        return FileResponse(found, headers={"Cache-Control": "no-store"})

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "application": "WanGP Cockpit",
            "version": rt.plugin.version,
            "runtime": "WanGP WebUI",
            "session": "ready" if rt.plugin._session is not None else "lazy",
        }

    @app.get("/api/plugins/health")
    def plugins_health(wait: bool = False):
        """Installed-vs-upstream state per plugin. First read is offline; ``?wait=1`` contacts remotes once."""
        if wait:
            return rt.plugin_health.refresh(wait=True)
        return rt.plugin_health.snapshot()

    @app.post("/api/plugins/health/refresh")
    def plugins_health_refresh():
        return rt.plugin_health.refresh(wait=False, force=True)

    @app.get("/api/plugins/health/history")
    def plugins_health_history():
        path = Path(rt.plugin._plugins_root()).resolve().parent.parent / "workspaces" / "studio_plugin_health.json"
        try:
            entries = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            entries = []
        return {"history": list(reversed(entries))[:20] if isinstance(entries, list) else []}

    @app.get("/api/environment")
    def environment():
        registry = {}
        manager = getattr(getattr(rt.plugin, "app", None), "plugin_manager", None)
        if manager is not None:
            try:
                registry = manager.get_all_plugins() or {}
            except Exception:
                registry = {}
        plugins_root = Path(rt.plugin._plugins_root())
        manifests = rt.plugin._sendto.manifests()
        entries = []
        for plugin_id, meta in KNOWN_PLUGINS.items():
            plugin = registry.get(plugin_id)
            installed = (plugins_root / plugin_id).is_dir()
            manifest = manifests.get(plugin_id)
            capabilities = list(meta["capabilities"])
            if manifest is not None:
                capabilities.append("sendto.inbox")
            entry = {
                "id": plugin_id,
                "state": "enabled" if plugin is not None else ("disabled" if installed else "not_installed"),
                "version": getattr(plugin, "version", None),
                "integration": meta["integration"],
                "capabilities": capabilities,
                "license": meta["license"],
            }
            if manifest is not None:
                entry["sendto"] = manifest.as_dict()
            entries.append(entry)
        for plugin_id, plugin in sorted(registry.items()):
            if plugin_id in KNOWN_PLUGINS:
                continue
            entries.append({
                "id": plugin_id,
                "state": "enabled",
                "version": getattr(plugin, "version", None),
                "integration": "native",
                "capabilities": [],
                "license": None,
            })
        repo_root = str(Path(__file__).resolve().parents[2])
        core_version = host_wan2gp_version(repo_root) or getattr(rt.plugin, "wan2gp_version", None) or "unknown"
        return {
            "core": {"version": core_version, "runtime": "WanGP WebUI"},
            "plugins": entries,
        }

    @app.get("/api/licenses")
    def plugin_licenses():
        base_dir = Path(__file__).resolve().parents[1]
        items = []
        for key, title, filename in (
            ("apache-2.0", "Apache License 2.0 (Cockpit code)", "LICENSE-APACHE-2.0.txt"),
            ("third-party", "Third-party notices", "THIRD_PARTY_NOTICES.md"),
        ):
            path = base_dir / filename
            try:
                text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else f"{filename} not found."
            except OSError as exc:
                text = f"Unable to read {filename}: {exc}"
            items.append({"id": key, "title": title, "filename": filename, "text": text})
        return {"licenses": items}

    @app.get("/api/telemetry")
    def telemetry_snapshot():
        try:
            return rt.telemetry.snapshot()
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Telemetry unavailable: {exc}") from exc
