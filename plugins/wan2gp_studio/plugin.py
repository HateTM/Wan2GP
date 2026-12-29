# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Lightweight full-screen WanGP Cockpit plugin backed by WanGP's in-process web session.

The plugin deliberately does not call shared.api.init(): Deepy's web_session()
binds this plugin to the already-running WanGP WebUI queue and runtime.
"""
from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from shared.utils.plugins import WAN2GPPlugin

from .routes import register_all_routes
from .runtime import (
    APP_TAB_ID,
    KNOWN_PLUGINS,
    MEDIA_MIME_TYPES,
    MEDIA_UPLOAD_MAX_BYTES,
    SENDTO_BRIDGE_JS,
    WEB_PATH,
    StudioRuntime,
    render_spa_html as _render_spa_html,
)
from .runtime_jobs import dedupe_messages as _dedupe_messages
from .sendto import SendToRegistry, inbox_append

__all__ = [
    "APP_TAB_ID",
    "KNOWN_PLUGINS",
    "MEDIA_MIME_TYPES",
    "MEDIA_UPLOAD_MAX_BYTES",
    "SENDTO_BRIDGE_JS",
    "WEB_PATH",
    "WanGPStudioPlugin",
    "_dedupe_messages",
    "_render_spa_html",
]


class WanGPStudioPlugin(WAN2GPPlugin):
    def __init__(self) -> None:
        super().__init__()
        self.name = "WanGP Cockpit"
        try:
            self.version = (
                json.loads((Path(__file__).resolve().parent / "plugin_info.json").read_text(encoding="utf-8"))
                .get("version")
                or "2.2.0-rc.1"
            )
        except Exception:
            self.version = "2.2.0-rc.1"
        self.description = "Lightweight full-screen workspace for WanGP models, generation and workflows."
        self.type = ["app"]
        self._session = None
        self._session_lock = threading.Lock()
        self._sendto = SendToRegistry(self._plugins_root, is_enabled=self._plugin_enabled)
        #: True once the hidden Gradio bridge is wired into the main UI.
        self._sendto_bridge_installed = False

    def setup_ui(self) -> None:
        self.request_global("server_config")
        self.request_global("app")
        for name in (
            "list_model_defs",
            "get_model_def",
            "get_base_model_type",
            "get_parent_model_type",
            "get_model_family",
            "get_default_settings",
            "get_lora_dir",
            "get_resolution_choices",
            "exec_prompt_enhancer_engine",
            "enhance_prompt",
            "get_prompt_enhancer_choices",
        ):
            self.request_global(name)
        self.register_web_app(WEB_PATH, self.create_web_app)
        self.add_tab(tab_id=APP_TAB_ID, label=self.name, component_constructor=self._build_app_tab)
        self.request_component("state")
        self.add_custom_js(SENDTO_BRIDGE_JS)
        try:
            self.insert_after("gen_status", self._build_sendto_bridge)
        except Exception as exc:  # a missing anchor must not break startup
            print(f"[Cockpit] SendTo bridge could not be registered: {exc}")

    def _build_app_tab(self):
        """WanGP UI tab holding the SPA in a same-origin iframe."""
        import gradio as gr

        gr.HTML(
            f"""<div class="wangp-addon-web-view">
  <iframe data-src=".{WEB_PATH}/?embedded=1" title="{self.name}" allow="fullscreen; clipboard-write" style="width:100%;height:calc(100vh - 150px);min-height:640px;border:0;background:#0b0d12"></iframe>
</div>
""",
            padding=False,
        )

    def _get_session(self):
        """Return one cached session bound to the existing WanGP WebUI queue."""
        if self._session is not None:
            return self._session
        with self._session_lock:
            if self._session is None:
                self._session = self.deepy.web_session()
        return self._session

    def get_session(self):
        return self._get_session()

    def release_model(self) -> None:
        """Free the VRAM the WanGP runtime holds via the already-loaded wgp module."""
        host = sys.modules.get("wgp")
        release = getattr(host, "release_model", None)
        if callable(release):
            release()

    @staticmethod
    def _plugins_root() -> str:
        """Folder that holds installed plugins (overridable for tests)."""
        override = os.environ.get("STUDIO_PLUGINS_ROOT")
        if override:
            return override
        return str(Path(__file__).resolve().parents[1])

    def _plugin_enabled(self, plugin_id: str) -> bool:
        manager = getattr(getattr(self, "app", None), "plugin_manager", None)
        if manager is None:
            return True
        try:
            return plugin_id in (manager.get_all_plugins() or {})
        except Exception:
            return False

    # -- SendTo bridge (Gradio side) ------------------------------------
    def _build_sendto_bridge(self):
        """Hidden Gradio controls allowing the SPA to deliver frames to host plugin inboxes."""
        import gradio as gr

        state_component = getattr(self, "state", None)
        with gr.Row(visible=True, elem_id="studio-sendto-bridge", elem_classes=["studio-sendto-bridge"]) as container:
            handoff_box = gr.Textbox(
                value="", show_label=False, container=False, interactive=True, elem_id="studio_sendto_token",
            )
            trigger = gr.Button("Send", elem_id="studio_sendto_trigger", visible=True)
            result = gr.Textbox(
                value="", show_label=False, container=False, interactive=False, elem_id="studio_sendto_result",
            )
        if state_component is None:
            print("[Cockpit] SendTo bridge is inactive: the host 'state' component was not found.")
            return container
        trigger.click(
            fn=self._apply_sendto_handoff,
            inputs=[state_component, handoff_box],
            outputs=[state_component, result],
            queue=False,
            show_progress="hidden",
            api_name=False,
            show_api=False,
        )
        self._sendto_bridge_installed = True
        return container

    def _apply_sendto_handoff(self, state, handoff_id):
        """Claim a parked hand-off and append it to the target plugin's inbox."""
        handoff_id = str(handoff_id or "").strip()
        if not handoff_id:
            return state, "missing"
        handoff = self._sendto.take(handoff_id)
        if handoff is None:
            return state, "expired"
        if not self._plugin_enabled(handoff.plugin):
            result = "disabled"
        elif not os.path.isfile(handoff.path):
            result = "missing-file"
        elif not inbox_append(state, handoff.inbox_key, handoff.path, handoff.slot):
            result = "no-state"
        else:
            result = f"sent:{handoff.slot}"
        self._sendto.finish(handoff_id, result)
        return state, result

    def _media_roots(self) -> list[str]:
        """Output roots of the installed WanGP plus optional workspace/fallback folders."""
        config = getattr(self, "server_config", None)
        if not isinstance(config, dict):
            config = {}
            try:
                config_path = Path(__file__).resolve().parents[2] / "wgp_config.json"
                config = json.loads(config_path.read_text(encoding="utf-8"))
            except Exception:
                config = {}
        roots = []
        for key in ("save_path", "image_save_path", "audio_save_path", "mesh_save_path"):
            value = config.get(key)
            if isinstance(value, str) and value.strip():
                roots.append(value)
        repo = Path(__file__).resolve().parents[2]
        workspaces = repo / "workspaces"
        if workspaces.is_dir():
            for record_path in sorted(workspaces.glob("*.json")):
                try:
                    record = json.loads(record_path.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if not isinstance(record, dict) or record.get("storage_mode") != "dedicated":
                    continue
                folder = record.get("folder")
                if isinstance(folder, str) and folder.strip():
                    folder_path = Path(folder)
                    if not folder_path.is_absolute():
                        folder_path = workspaces / folder_path
                    roots.append(str(folder_path))
        workflow_outputs = repo / "plugins" / "wan2gp-wanflow-ui" / "workflow_outputs"
        if workflow_outputs.is_dir():
            roots.append(str(workflow_outputs))
        workspaces_setting = config.get("workspaces_dir") if isinstance(config, dict) else None
        graph_ws = Path(workspaces_setting) if isinstance(workspaces_setting, str) and workspaces_setting.strip() else (repo / "workspaces")
        graph_outputs = graph_ws / "studio" / "graph_outputs"
        if str(graph_outputs) not in roots:
            roots.append(str(graph_outputs))
        return roots

    def create_web_app(self) -> FastAPI:
        app = FastAPI(
            title="WanGP Cockpit",
            version=self.version,
            docs_url=None,
            redoc_url=None,
            openapi_url=None,
        )

        @app.middleware("http")
        async def studio_security_headers(request: Request, call_next):
            response = await call_next(request)
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
            if request.url.path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-store"
            if "content-security-policy" not in {key.lower() for key in response.headers}:
                response.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
            return response

        rt = StudioRuntime(self)
        register_all_routes(app, rt)
        return app
