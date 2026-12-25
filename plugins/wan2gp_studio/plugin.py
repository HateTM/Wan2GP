# Copyright (c) 2026 WanGP Studio contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Lightweight full-screen Studio frontend backed by WanGP's in-process web session.

The plugin deliberately does not call shared.api.init(): Deepy's web_session()
binds this plugin to the already-running WanGP WebUI queue and runtime.
"""
import asyncio
import copy
import importlib
import json
import os
import sys
import threading
import time
import uuid
from collections import deque
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from shared.utils.plugins import WAN2GPPlugin

from .media_index import (
    AUDIO_EXTENSIONS,
    IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    MediaIndex,
    media_id_for,
    thumbnail_bytes,
)
from .workflow_compat import WorkflowCompat, WorkflowImportError, WorkflowLimitError, WorkflowUnavailable
from .telemetry import Telemetry
from .sendto import SendToError, SendToRegistry, inbox_append
from .graph.native_settings import build_native_settings, build_resolution_choices
from .graph.ir import (
    CONFIG_NODE_TYPES,
    DEFERRED_NODE_REASONS,
    DEFERRED_NODE_TYPES,
    GENERATION_NODE_TYPES,
    INPUT_NODE_TYPES,
    PROCESS_NODE_TYPES_V1,
    SCHEMA as GRAPH_SCHEMA,
    V1_NODE_TYPES,
    node_ports,
    normalize_graph,
    validate_graph,
)
from .graph.store import BlockStore, GraphStore
from .graph.comfy import GraphImportError, export_comfyui_ui, import_payload
from .graph.runner import (
    GraphRunConflictError,
    GraphRunLimitError,
    GraphRunner,
    GraphSessionUnavailableError,
)
from .graph.templates import build_templates
from .pose_targets import pose_control_note_for_model, pose_targets_for_model

_SPA_BOOT_META_MARKER = "<!--STUDIO_API_BASE_META-->"


def _render_spa_html(index_path: Path, api_base: str) -> str:
    import html as _html

    text = index_path.read_text(encoding="utf-8")
    meta = f'<meta name="studio-api-base" content="{_html.escape(api_base, quote=True)}">'
    if _SPA_BOOT_META_MARKER in text:
        return text.replace(_SPA_BOOT_META_MARKER, meta, 1)
    if "</head>" in text:
        return text.replace("</head>", f"  {meta}\n</head>", 1)
    return meta + text


#: Injected into the WanGP UI. It turns ``?studio_sendto=<handoff id>`` into a real
#: hand-off: the hidden Studio bridge receives the live Gradio session state, adds
#: the frame to the target plugin's inbox, and this script then selects that
#: plugin's tab so the plugin drains the inbox into the picked slot.
SENDTO_BRIDGE_JS = r"""
(() => {
  const STYLE_ID = "studio-sendto-style";
  function appRoot(){return window.gradioApp ? window.gradioApp() : (document.querySelector("gradio-app")?.shadowRoot || document);}
  function field(id){return appRoot().querySelector(`#${id} textarea, #${id} input`);}
  function button(id){return appRoot().querySelector(`#${id} button, #${id}`);}
  function sleep(ms){return new Promise((resolve) => setTimeout(resolve, ms));}
  function toast(text, bad){
    let host = document.getElementById("studio-sendto-toast");
    if(!host){
      host = document.createElement("div");
      host.id = "studio-sendto-toast";
      host.style.cssText = "position:fixed;right:18px;bottom:18px;z-index:2147483000;max-width:420px;padding:12px 16px;border-radius:10px;background:#1b2430;color:#f4f7fb;font:13px/1.45 system-ui,sans-serif;box-shadow:0 10px 30px rgba(0,0,0,.35);opacity:0;transition:opacity .18s ease";
      document.body.appendChild(host);
    }
    host.textContent = text;
    host.style.background = bad ? "#5a1f24" : "#1b2430";
    host.style.opacity = "1";
  }
  function installStyle(){
    if(document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = "#studio-sendto-bridge{display:none !important;}";
    document.head.appendChild(style);
  }
  async function waitFor(check, timeout = 15000, step = 150){
    const deadline = Date.now() + timeout;
    while(Date.now() < deadline){
      try{ const value = await check(); if(value) return value; }catch(_error){}
      await sleep(step);
    }
    return null;
  }
  function tabByName(name){
    const wanted = String(name || "").replace(/[^a-z0-9]/gi, "").toLowerCase();
    if(!wanted) return null;
    const candidates = appRoot().querySelectorAll('[role="tab"], button');
    for(const candidate of candidates){
      const text = String(candidate.textContent || "").replace(/[^a-z0-9]/gi, "").toLowerCase();
      if(text === wanted) return candidate;
    }
    return null;
  }
  async function statusOf(handoffId){
    const response = await fetch("studio/api/sendto/" + encodeURIComponent(handoffId), {credentials: "same-origin"});
    if(!response.ok) throw new Error("status " + response.status);
    return response.json();
  }
  function dropTokenFromAddress(){
    try{
      const url = new URL(window.location.href);
      if(!url.searchParams.has("studio_sendto")) return;
      url.searchParams.delete("studio_sendto");
      window.history.replaceState({}, "", url.pathname + url.search + url.hash);
    }catch(_error){}
  }
  async function run(handoffId){
    let info = null;
    try{ info = await statusOf(handoffId); }catch(error){ toast("Send to plugin: " + error.message, true); dropTokenFromAddress(); return; }
    if(!info || info.status !== "pending"){
      toast("Send to plugin: this hand-off is no longer pending. Send it again from Studio.", true);
      dropTokenFromAddress();
      return;
    }
    const handoff = info.handoff || {};
    const element = await waitFor(() => field("studio_sendto_token"));
    const trigger = await waitFor(() => button("studio_sendto_trigger"));
    if(!element || !trigger){
      toast("Send to plugin: the WanGP bridge is not installed. Restart WanGP after updating Studio.", true);
      dropTokenFromAddress();
      return;
    }
    element.value = handoffId;
    element.dispatchEvent(new Event("input", {bubbles: true}));
    element.dispatchEvent(new Event("change", {bubbles: true}));
    await sleep(80);
    trigger.click();
    const delivery = await waitFor(async () => (await statusOf(handoffId)).delivery, 12000, 250);
    if(!delivery){
      toast("Send to plugin: WanGP did not accept the frame. Retry from Studio.", true);
      dropTokenFromAddress();
      return;
    }
    if(!delivery.startsWith("sent:")){
      const reasons = {"disabled":"The target plugin is disabled.", "missing-file":"The source file is no longer available.", "no-state":"WanGP could not access the plugin inbox."};
      toast("Send to plugin: " + (reasons[delivery] || delivery), true);
      dropTokenFromAddress();
      return;
    }
    const label = (handoff.plugin_label || "plugin") + (handoff.slot_label ? " · " + handoff.slot_label : "");
    const tab = await waitFor(() => tabByName(handoff.tab), 8000, 250);
    if(tab){ tab.click(); toast("Sent to " + label); }
    else { toast("Sent to " + label + " — switch to that tab to load the frame."); }
    dropTokenFromAddress();
  }
  installStyle();
  const pendingSend = new URLSearchParams(window.location.search).get("studio_sendto");
  if(pendingSend) run(pendingSend);
  else if(new URLSearchParams(window.location.search).get("studio_image_editor") === "1"){
    waitFor(() => tabByName("Image Suite"), 8000, 250).then((tab) => {
      if(tab) tab.click();
      else toast("ImageSuite tab is unavailable. Check the Plugin Manager.", true);
    });
  }
})();
"""


MEDIA_UPLOAD_MAX_BYTES = 512 * 1024 * 1024
_ILLEGAL_FILENAME_CHARACTERS = str.maketrans({character: "_" for character in '\\/:*?"<>|'})
_MEDIA_MIME_TYPES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
    ".bmp": "image/bmp", ".tif": "image/tiff", ".tiff": "image/tiff",
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mkv": "video/x-matroska", ".webm": "video/webm",
    ".mov": "video/quicktime", ".avi": "video/x-msvideo",
    ".wav": "audio/wav", ".mp3": "audio/mpeg", ".flac": "audio/flac", ".ogg": "audio/ogg",
    ".opus": "audio/opus", ".m4a": "audio/mp4", ".aac": "audio/aac",
    ".wgpworld": "application/zip", ".wgpapp": "application/zip",
}


def _safe_upload_name(filename: str, extension: str) -> str:
    name = os.path.basename((filename or "").replace("\\", "/"))
    stem = os.path.splitext(name)[0] or "upload"
    stem = stem.translate(_ILLEGAL_FILENAME_CHARACTERS)
    stem = "".join(character for character in stem if ord(character) >= 32).strip(" .")
    if not stem:
        stem = "upload"
    return stem[:120] + extension


def _unique_destination(directory: str, name: str) -> str:
    candidate = os.path.join(directory, name)
    if not os.path.exists(candidate):
        return candidate
    stem, extension = os.path.splitext(name)
    counter = 1
    while True:
        candidate = os.path.join(directory, f"{stem} ({counter}){extension}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1


KNOWN_PLUGINS = {
    "wan2gp-wanflow-ui": {"integration": "L2", "capabilities": ["workflow.catalog", "workflow.run"], "license": "Apache-2.0"},
    "wan2gp-status-pro": {"integration": "L2 (data)", "capabilities": ["telemetry.sources"], "license": "public-domain"},
    "models_manager": {"integration": "L2 (bundled)", "capabilities": ["models.inventory"], "license": "project"},
    "ImageSuite-Wan2GP": {"integration": "L1", "capabilities": [], "license": "WanGP-Community-2.0"},
    "wan2gp-lora-manager": {"integration": "L1", "capabilities": [], "license": "none"},
    "wan2gp-queue-editor": {"integration": "L1", "capabilities": [], "license": "none"},
}


def _dedupe_messages(values: list[str]) -> list[str]:
    """Remove duplicate messages while keeping their original order."""
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


class _JobRecord:
    """Small, bounded in-memory view of a WanGP SessionJob."""

    def __init__(self, job_id: str, model_type: str, prompt: str) -> None:
        self.id = job_id
        self.model_type = model_type
        self.prompt = prompt[:240]
        #: Original submission payload (deep copy) for "repeat with the same
        #: settings"; None on records created before it existed.
        self.settings = None
        self.status = "submitting"
        self.progress = 0
        self.phase = "queued"
        self.message = "Submitting to WanGP queue"
        self.created_at = time.time()
        self.updated_at = self.created_at
        self.generated_files: list[str] = []
        self.errors: list[str] = []
        self.session_job = None
        self._lock = threading.Lock()
        self._events: deque[dict[str, Any]] = deque(maxlen=100)
        self._next_event_id = 1

    def emit(self, kind: str, data: Any = None) -> None:
        if is_dataclass(data):
            data = asdict(data)
        with self._lock:
            self._events.append({
                "id": self._next_event_id,
                "kind": kind,
                "data": data,
                "timestamp": time.time(),
            })
            self._next_event_id += 1
            self.updated_at = time.time()

    def update_progress(self, update: Any) -> None:
        progress = max(0, min(100, int(getattr(update, "progress", 0) or 0)))
        phase = str(getattr(update, "phase", "") or "running")
        status = str(getattr(update, "status", "") or phase)
        with self._lock:
            self.progress = progress
            self.phase = phase
            self.message = status
            self.status = "running"
            self.updated_at = time.time()
        self.emit("progress", {
            "progress": progress,
            "phase": phase,
            "status": status,
            "current_step": getattr(update, "current_step", None),
            "total_steps": getattr(update, "total_steps", None),
            "task_index": getattr(update, "task_index", None),
            "task_count": getattr(update, "task_count", None),
        })

    def snapshot(self, *, include_settings: bool = True) -> dict[str, Any]:
        with self._lock:
            return {
                "id": self.id,
                "model_type": self.model_type,
                "prompt": self.prompt,
                "status": self.status,
                "progress": self.progress,
                "phase": self.phase,
                "message": self.message,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "generated_files": list(self.generated_files),
                "errors": list(self.errors),
                **({"settings": copy.deepcopy(self.settings)} if include_settings else {}),
            }

    def events_after(self, event_id: int) -> tuple[list[dict[str, Any]], int]:
        with self._lock:
            events = [event for event in self._events if event["id"] > event_id]
            latest = self._next_event_id - 1
        return events, latest


class _StudioCallbacks:
    def __init__(self, record: _JobRecord) -> None:
        self.record = record

    def on_status(self, status: str) -> None:
        message = str(status or "").strip()
        if message:
            with self.record._lock:
                self.record.message = message
                self.record.updated_at = time.time()
            self.record.emit("status", {"message": message})

    def on_progress(self, update: Any) -> None:
        self.record.update_progress(update)

    def on_preview(self, preview: Any) -> None:
        # Never retain PIL images or MP4 preview bytes in browser/backend memory.
        self.record.emit("preview", {
            "phase": str(getattr(preview, "phase", "") or ""),
            "progress": int(getattr(preview, "progress", 0) or 0),
            "has_image": getattr(preview, "image", None) is not None,
            "has_video": getattr(preview, "video", None) is not None,
        })

    def on_error(self, error: Any) -> None:
        message = str(getattr(error, "message", error) or "WanGP reported an error")
        with self.record._lock:
            self.record.errors.append(message)
            self.record.updated_at = time.time()
        self.record.emit("error", {"message": message})


class WanGPStudioPlugin(WAN2GPPlugin):
    def __init__(self) -> None:
        super().__init__()
        self.name = "WanGP Studio"
        try:
            self.version = (
                json.loads((Path(__file__).resolve().parent / "plugin_info.json").read_text(encoding="utf-8"))
                .get("version")
                or "2.0.0"
            )
        except Exception:
            self.version = "2.0.0"
        self.description = "Lightweight full-screen workspace for WanGP models, generation and workflows."
        self.type = ["app"]
        self._session = None
        self._session_lock = threading.Lock()
        self._sendto = SendToRegistry(self._plugins_root, is_enabled=self._plugin_enabled)
        #: True once the hidden Gradio bridge is wired into the main UI. Without
        #: it Studio still serves every route, but a send has nowhere to land.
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
        ):
            self.request_global(name)
        self.register_web_app("/studio", self.create_web_app)
        # SendTo needs the session state and a hidden control in the main UI: a
        # Studio request has no Gradio session of its own.
        self.request_component("state")
        self.add_custom_js(SENDTO_BRIDGE_JS)
        try:
            self.insert_after("gen_status", self._build_sendto_bridge)
        except Exception as exc:  # a missing anchor must not break startup
            print(f"[Studio] SendTo bridge could not be registered: {exc}")

    def _get_session(self):
        """Return one cached session bound to the existing WanGP WebUI queue."""
        if self._session is not None:
            return self._session
        with self._session_lock:
            if self._session is None:
                # Do not initialize another runtime. Join the already-running WebUI queue.
                self._session = self.deepy.web_session()
        return self._session

    def get_session(self):
        return self._get_session()

    def release_model(self) -> None:
        """Free the VRAM the WanGP runtime holds.

        Bridge to the host's own release_model(): the wgp module is already
        loaded in this process, so no import-time work happens here."""
        host = sys.modules.get("wgp")
        release = getattr(host, "release_model", None)
        if callable(release):
            release()

    def _wanflow_enabled(self) -> bool:
        """WanFlow UI counts as enabled only when the Plugin Manager loaded it."""
        manager = getattr(getattr(self, "app", None), "plugin_manager", None)
        if manager is None:
            return True  # no registry context (tests): assume installed means usable
        try:
            return "wan2gp-wanflow-ui" in (manager.get_all_plugins() or {})
        except Exception:
            return False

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
            return True  # no registry context (tests): installed is the best answer we have
        try:
            return plugin_id in (manager.get_all_plugins() or {})
        except Exception:
            return False

    # -- SendTo bridge (Gradio side) ------------------------------------
    def _build_sendto_bridge(self):
        """Hidden Gradio controls the Studio web app cannot own itself.

        A Studio HTTP handler never sees a Gradio session, so the frame cannot be
        written into another plugin's inbox from there. This control lives in the
        main UI: the injected JS fills the token and clicks it, the callback below
        receives the real ``state`` dict and performs the inbox append.
        """
        import gradio as gr

        state_component = getattr(self, "state", None)
        with gr.Row(visible=True, elem_id="studio-sendto-bridge", elem_classes=["studio-sendto-bridge"]) as container:
            handoff_box = gr.Textbox(
                value="",
                show_label=False,
                container=False,
                interactive=True,
                elem_id="studio_sendto_token",
            )
            trigger = gr.Button("Send", elem_id="studio_sendto_trigger", visible=True)
            result = gr.Textbox(
                value="",
                show_label=False,
                container=False,
                interactive=False,
                elem_id="studio_sendto_result",
            )
        if state_component is None:
            print("[Studio] SendTo bridge is inactive: the host 'state' component was not found.")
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
        # Delivery-time re-check: the plugin may have been disabled (or
        # uninstalled) between create() and the bridge firing.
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
        """Output roots of the installed WanGP plus optional media folders."""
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

    def create_web_app(self):
        from fastapi import FastAPI, File, HTTPException, Request, UploadFile
        from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
        from fastapi.staticfiles import StaticFiles
        from starlette.concurrency import run_in_threadpool

        web_dir = Path(__file__).resolve().parent / "web"
        assets_dir = web_dir / "assets"
        app = FastAPI(
            title="WanGP Studio",
            version=self.version,
            docs_url=None,
            redoc_url=None,
            openapi_url=None,
        )
        @app.middleware("http")
        async def studio_security_headers(request: Request, call_next):
            response = await call_next(request)
            response.headers["X-Frame-Options"] = "DENY"
            # Dynamic API data must never be served from the browser cache:
            # heuristic caching of unmarked GET 200s made the job/run polls
            # return stale records (audit V4, e2e chain test).
            if request.url.path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-store"

            if "content-security-policy" not in {key.lower() for key in response.headers}:
                response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
            return response

        jobs: dict[str, _JobRecord] = {}
        jobs_lock = threading.Lock()
        media_index = MediaIndex(self._media_roots)
        # Warm the shared thumbnail engine outside the request path: its cold
        # import chain takes ~20 s, and the first gallery view fires two dozen
        # thumbnail requests at once - without the warm-up they would all sit
        # on the import lock and occupy every threadpool thread.
        def _warm_thumbnails() -> None:
            # the warm-up is best-effort: a module stubbed out (tests) or a
            # broken optional dependency must not surface as an unhandled
            # thread exception
            try:
                importlib.import_module("shared.deepy.thumbnails")
            except Exception:
                pass

        threading.Thread(
            target=_warm_thumbnails,
            name="studio-thumbnail-warmup",
            daemon=True,
        ).start()
        from .plugin_health import PluginHealthService, host_wan2gp_version

        plugin_health = PluginHealthService(
            lambda: self._plugins_root(),
            wangp_version=lambda: host_wan2gp_version(str(Path(__file__).resolve().parents[2])),
        )

        def session_or_503():
            try:
                return self._get_session()
            except Exception as exc:
                raise HTTPException(status_code=503, detail=f"WanGP web session is not ready: {exc}") from exc

        spa_dir = Path(__file__).resolve().parent / "web" / "spa"
        spa_assets_dir = spa_dir / "assets"

        @app.get("/", include_in_schema=False)
        def index(request: Request):
            index_file = spa_dir / "index.html"
            root_path = str(request.scope.get("root_path") or "").rstrip("/")
            api_base = f"{root_path}/api/"
            if not index_file.is_file():
                return HTMLResponse(
                    "<!doctype html><html><body style='font-family:sans-serif;padding:32px;color:#e9eef8;background:#0b0e14'>"
                    "<h2>WanGP Studio SPA is not built yet</h2>"
                    "<p>Build it once with <code>cd plugins/wan2gp_studio/frontend &amp;&amp; npm ci &amp;&amp; npm run build</code>.</p>"
                    "<p>Rollback tag before cutover: <code>studio-v1.8-legacy</code>.</p>"
                    "</body></html>",
                    status_code=503,
                    headers={"Cache-Control": "no-store"},
                )
            return HTMLResponse(
                _render_spa_html(index_file, api_base),
                headers={"Cache-Control": "no-store"},
            )

        legacy_web_dir = Path(__file__).resolve().parent / "web"
        legacy_assets_dir = legacy_web_dir / "assets"

        def _asset_file(root_dir: Path, rel_path: str) -> Path | None:
            candidate = (root_dir / rel_path).resolve()
            try:
                candidate.relative_to(root_dir.resolve())
            except ValueError:
                return None
            return candidate if candidate.is_file() else None

        @app.get("/assets/{asset_path:path}", include_in_schema=False)
        def studio_static_asset(asset_path: str):
            # SPA bundles first; fall back to legacy web/assets so /studio/legacy/ keeps working.
            found = _asset_file(spa_assets_dir, asset_path) or _asset_file(legacy_assets_dir, asset_path)
            if found is None:
                raise HTTPException(status_code=404, detail="Asset not found")
            return FileResponse(found, headers={"Cache-Control": "public, max-age=3600"})

        def _render_legacy_html(root_path: str) -> HTMLResponse:
            legacy_index = legacy_web_dir / "index.html"
            if not legacy_index.is_file():
                raise HTTPException(status_code=404, detail="Legacy Studio files are not present.")
            raw = legacy_index.read_text(encoding="utf-8")
            base_tag = f'<base href="{root_path}/">'
            if "<head>" in raw:
                raw = raw.replace("<head>", "<head>" + base_tag, 1)
            else:
                raw = base_tag + raw
            return HTMLResponse(raw, headers={"Cache-Control": "no-store"})

        @app.get("/legacy", include_in_schema=False)
        def legacy_index_no_slash(request: Request):
            root_path = str(request.scope.get("root_path") or "").rstrip("/")
            return _render_legacy_html(root_path)

        @app.get("/legacy/", include_in_schema=False)
        def legacy_index_with_slash(request: Request):
            root_path = str(request.scope.get("root_path") or "").rstrip("/")
            return _render_legacy_html(root_path)

        @app.get("/api/health")
        def health():
            return {
                "status": "ok",
                "application": "WanGP Studio",
                "version": self.version,
                "runtime": "WanGP WebUI",
                "session": "ready" if self._session is not None else "lazy",
            }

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
            session = session_or_503()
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
            session = session_or_503()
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
            session = session_or_503()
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
                    getattr(self, "get_resolution_choices", None),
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
            session = session_or_503()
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

        @app.get("/api/media")
        def list_media(
            kind: str | None = None,
            q: str = "",
            sort: str = "date_desc",
            limit: int = 50,
            offset: int = 0,
        ):
            media_index.refresh()
            return media_index.query(kind=kind, q=q, sort=sort, limit=limit, offset=offset)

        @app.get("/api/media/roots")
        def media_roots(force: bool = False):
            media_index.refresh(force=force)
            return media_index.stats()

        @app.get("/api/media/{media_id}")
        def media_detail(media_id: str):
            media_index.refresh()
            entry = media_index.get(media_id)
            if entry is None:
                raise HTTPException(status_code=404, detail="Media item not found.")
            return media_index.detail(entry)

        @app.get("/api/media/{media_id}/thumbnail")
        def media_thumbnail(media_id: str):
            media_index.refresh()
            entry = media_index.get(media_id)
            if entry is None:
                raise HTTPException(status_code=404, detail="Media item not found.")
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
            media_index.refresh()
            entry = media_index.get(media_id)
            if entry is None:
                raise HTTPException(status_code=404, detail="Media item not found.")
            if not confirm:
                raise HTTPException(status_code=400, detail="Deletion requires confirm=true.")
            try:
                media_index.delete(media_id)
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
            config = getattr(self, "server_config", None)
            if not isinstance(config, dict):
                config = {}
            folder_key = {"image": "image_save_path", "video": "save_path", "audio": "audio_save_path"}[kind]
            target_dir = config.get(folder_key) or config.get("save_path")
            if not isinstance(target_dir, str) or not target_dir.strip():
                raise HTTPException(status_code=500, detail="WanGP output folder is not configured.")
            target_dir = os.path.abspath(os.path.expanduser(target_dir.strip()))
            os.makedirs(target_dir, exist_ok=True)
            destination = _unique_destination(target_dir, _safe_upload_name(file.filename, extension))
            temp_path = os.path.join(target_dir, f".upload-{uuid.uuid4().hex}.tmp")
            written = 0
            handle = None
            try:
                handle = await run_in_threadpool(open, temp_path, "wb")
                while True:
                    chunk = await file.read(1024 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > MEDIA_UPLOAD_MAX_BYTES:
                        raise HTTPException(status_code=413, detail="File is larger than 512 MB")
                    await run_in_threadpool(handle.write, chunk)
                await run_in_threadpool(handle.close)
                handle = None
                await run_in_threadpool(os.replace, temp_path, destination)
            except HTTPException:
                if handle is not None:
                    await run_in_threadpool(handle.close)
                if os.path.exists(temp_path):
                    await run_in_threadpool(os.remove, temp_path)
                raise
            except Exception as exc:
                if handle is not None:
                    await run_in_threadpool(handle.close)
                if os.path.exists(temp_path):
                    await run_in_threadpool(os.remove, temp_path)
                raise HTTPException(status_code=500, detail=f"Could not store the uploaded file: {exc}") from exc
            entry = media_index.index_file(destination)
            if entry is None:
                raise HTTPException(status_code=500, detail="Uploaded file was not indexed.")
            return {"item": media_index.card(entry, include_path=True)}

        @app.get("/api/media/{media_id}/file")
        def media_file(media_id: str):
            media_index.refresh()
            entry = media_index.get(media_id)
            if entry is None:
                raise HTTPException(status_code=404, detail="Media item not found.")
            path = entry["path"]
            if not media_index._inside_roots(path):
                raise HTTPException(status_code=403, detail="Media file is outside the indexed roots.")
            extension = os.path.splitext(path)[1].lower()
            media_type = _MEDIA_MIME_TYPES.get(extension, "application/octet-stream")
            return FileResponse(
                path,
                media_type=media_type,
                filename=entry["name"],
                content_disposition_type="inline",
            )

        # -- SendTo ----------------------------------------------------
        @app.get("/api/sendto/targets")
        def sendto_targets():
            return {
                "targets": self._sendto.targets(),
                "bridge": bool(self._sendto_bridge_installed),
            }

        # -- Plugin health ----------------------------------------------
        @app.get("/api/plugins/health")
        def plugins_health(wait: bool = False):
            """Installed-vs-upstream state per plugin. The first read is an
            offline snapshot; ``?wait=1`` also contacts the remotes once."""
            if wait:
                return plugin_health.refresh(wait=True)
            return plugin_health.snapshot()

        @app.post("/api/plugins/health/refresh")
        def plugins_health_refresh():
            return plugin_health.refresh(wait=False, force=True)

        @app.get("/api/plugins/health/history")
        def plugins_health_history():
            path = Path(self._plugins_root()).resolve().parent.parent / "workspaces" / "studio_plugin_health.json"
            try:
                entries = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                entries = []
            return {"history": list(reversed(entries))[:20] if isinstance(entries, list) else []}

        @app.post("/api/media/{media_id}/sendto")
        async def sendto_media(media_id: str, request: Request):
            media_index.refresh()
            entry = media_index.get(media_id)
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
                    manifests = self._sendto.manifests()
                    if len(manifests) != 1:
                        raise SendToError(
                            400,
                            "Choose the plugin this frame goes to.",
                            extra={"plugins": sorted(manifests)},
                        )
                    plugin_id = next(iter(manifests))
                handoff = self._sendto.create(entry["path"], entry["kind"], plugin_id, slot)
            except SendToError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.payload()) from exc
            return {
                "handoff_id": handoff.handoff_id,
                "url": f"/?studio_sendto={handoff.handoff_id}",
                "bridge": bool(self._sendto_bridge_installed),
                "handoff": handoff.as_dict(include_path=False),
            }

        @app.get("/api/sendto/{handoff_id}")
        def sendto_status(handoff_id: str):
            payload = {"status": self._sendto.status(handoff_id)}
            delivery = self._sendto.delivery(handoff_id)
            if delivery is not None:
                payload["delivery"] = delivery
            handoff = self._sendto.peek(handoff_id)
            if handoff is not None:
                payload["handoff"] = handoff.as_dict(include_path=False)
            return payload

        workflow = WorkflowCompat(
            self,
            plugins_root=os.environ.get("STUDIO_PLUGINS_ROOT") or None,
            enabled_provider=self._wanflow_enabled,
            min_version="0.1.0",
            # V4.5 audit: terminal runs join the persisted task registry so
            # the Queue survives restarts like the generation jobs do
            run_finished_callback=lambda record: _persist_finished_run(record),
        )
        graph_runner: GraphRunner | None = None
        telemetry = Telemetry(
            jobs_provider=lambda: [record.snapshot() for record in list(jobs.values())],
            workflow_provider=lambda: workflow.recent_runs(),
        )

        def workflow_gate():
            state = workflow.state()
            if state != "available":
                messages = {
                    "not_installed": "WanFlow UI is not installed. Install it from the WanGP Plugin Manager, then restart.",
                    "disabled": "WanFlow UI is installed but disabled. Enable it in the Plugin Manager and restart WanGP.",
                    "incompatible": f"WanFlow UI {workflow.version()} is older than the supported minimum {workflow.min_version}. Update the plugin.",
                }
                raise HTTPException(status_code=503, detail={
                    "state": state,
                    "plugin": "wan2gp-wanflow-ui",
                    "message": messages[state],
                    "fallback": {"href": "/", "label": "Open WanFlow UI (native tab)"},
                })
            return workflow

        @app.get("/api/environment")
        def environment():
            registry = {}
            manager = getattr(getattr(self, "app", None), "plugin_manager", None)
            if manager is not None:
                try:
                    registry = manager.get_all_plugins() or {}
                except Exception:
                    registry = {}
            plugins_root = Path(self._plugins_root())
            manifests = self._sendto.manifests()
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
            core_version = host_wan2gp_version(repo_root) or getattr(self, "wan2gp_version", None) or "unknown"
            return {
                "core": {"version": core_version, "runtime": "WanGP WebUI"},
                "plugins": entries,
            }

        @app.get("/api/licenses")
        def plugin_licenses():
            base_dir = Path(__file__).resolve().parent
            items = []
            for key, title, filename in (
                ("apache-2.0", "Apache License 2.0 (Studio code)", "LICENSE-APACHE-2.0.txt"),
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
                return telemetry.snapshot()
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Telemetry unavailable: {exc}") from exc

        @app.get("/api/workflow/status")
        def workflow_status():
            return workflow.info()

        @app.get("/api/workflow/catalog")
        def workflow_catalog():
            workflow_gate()
            try:
                return workflow.catalog()
            except WorkflowUnavailable as exc:
                raise HTTPException(status_code=503, detail={"state": "unavailable", "message": str(exc)}) from exc
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Could not build the workflow catalog: {exc}") from exc

        @app.get("/api/workflow/workflows")
        def workflow_list():
            workflow_gate()
            return workflow.workflows()

        @app.get("/api/workflow/templates")
        def workflow_templates():
            workflow_gate()
            try:
                return {"templates": workflow.templates()}
            except WorkflowUnavailable as exc:
                raise HTTPException(status_code=503, detail={"state": "unavailable", "message": str(exc)}) from exc

        @app.get("/api/workflow/workflows/{slug}/export")
        def workflow_export(slug: str, format: str = "wanflow"):
            workflow_gate()
            try:
                payload = workflow.export_workflow(slug, format)
            except FileNotFoundError:
                raise HTTPException(status_code=404, detail=f"Workflow not found: {slug}") from None
            except WorkflowImportError as exc:
                raise HTTPException(status_code=400, detail={"message": str(exc), "report": exc.report}) from exc
            suffix = "comfyui" if str(format).lower().startswith("comfyui") else "wanflow"
            return JSONResponse(
                payload,
                headers={"Content-Disposition": f'attachment; filename="{slug}.{suffix}.json"'},
            )

        @app.post("/api/workflow/import")
        async def workflow_import(request: Request):
            workflow_gate()
            payload = await request.json()
            name = payload.get("name") if isinstance(payload, dict) else None
            try:
                return workflow.import_workflow(payload, name)
            except WorkflowImportError as exc:
                raise HTTPException(status_code=422, detail={"message": str(exc), "report": exc.report}) from exc
            except WorkflowUnavailable as exc:
                raise HTTPException(status_code=503, detail={"state": "unavailable", "message": str(exc)}) from exc

        @app.post("/api/workflow/blocks")
        async def workflow_save_block(request: Request):
            workflow_gate()
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request must contain a graph object.")
            try:
                return workflow.save_block(graph, payload.get("name"))
            except WorkflowUnavailable as exc:
                raise HTTPException(status_code=503, detail={"state": "unavailable", "message": str(exc)}) from exc
            except (ValueError, KeyError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        @app.delete("/api/workflow/blocks/{block_id}")
        def workflow_delete_block(block_id: str):
            workflow_gate()
            try:
                return workflow.delete_block(block_id)
            except WorkflowUnavailable as exc:
                raise HTTPException(status_code=503, detail={"state": "unavailable", "message": str(exc)}) from exc
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

        @app.get("/api/workflow/workflows/{slug}")
        def workflow_get(slug: str):
            workflow_gate()
            try:
                return workflow.load(slug)
            except FileNotFoundError:
                raise HTTPException(status_code=404, detail=f"Workflow not found: {slug}") from None

        async def _save_workflow(request: Request, slug: str | None = None):
            workflow_gate()
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request must contain a graph object.")
            try:
                return workflow.save(graph, payload.get("name"), workflow_id=slug)
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Invalid workflow: {exc}") from exc

        @app.post("/api/workflow/workflows")
        async def workflow_create(request: Request):
            return await _save_workflow(request)

        @app.put("/api/workflow/workflows/{slug}")
        async def workflow_save(slug: str, request: Request):
            return await _save_workflow(request, slug)

        @app.delete("/api/workflow/workflows/{slug}")
        def workflow_delete(slug: str):
            workflow_gate()
            workflow.delete(slug)
            return {"deleted": slug}

        @app.post("/api/workflow/validate")
        async def workflow_validate(request: Request):
            workflow_gate()
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request must contain a graph object.")
            try:
                return workflow.validate(graph)
            except WorkflowUnavailable as exc:
                raise HTTPException(status_code=503, detail={"state": "unavailable", "message": str(exc)}) from exc

        def start_workflow(graph, inputs):
            workflow_gate()
            try:
                return workflow.start_run(graph, inputs)
            except WorkflowLimitError as exc:
                raise HTTPException(status_code=429, detail={"state": "limit", "message": str(exc)}) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            except WorkflowUnavailable as exc:
                raise HTTPException(status_code=503, detail={"state": "unavailable", "message": str(exc)}) from exc
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Could not start the workflow: {exc}") from exc

        @app.post("/api/workflow/runs")
        async def workflow_run(request: Request):
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request must contain a graph object.")
            inputs = payload.get("inputs")
            return start_workflow(graph, inputs if isinstance(inputs, list) else [])

        @app.get("/api/workflow/runs/{run_id}")
        def workflow_run_snapshot(run_id: str):
            snapshot = workflow.snapshot(run_id)
            if snapshot is None:
                raise HTTPException(status_code=404, detail="Workflow run not found.")
            return snapshot

        @app.get("/api/workflow/runs/{run_id}/events")
        async def workflow_run_events(run_id: str, request: Request):
            if workflow.snapshot(run_id) is None:
                raise HTTPException(status_code=404, detail="Workflow run not found.")
            try:
                cursor = int(request.query_params.get("cursor") or request.headers.get("last-event-id") or 0)
            except ValueError:
                cursor = 0

            async def stream():
                position = max(0, cursor)
                last_beat = time.monotonic()
                while True:
                    bundle = workflow.events_after(run_id, position)
                    if bundle is None:
                        yield "event: end\ndata: {}\n\n"
                        return
                    events, latest = bundle
                    for event in events:
                        position = event["id"]
                        yield f"id: {position}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
                    snapshot = workflow.snapshot(run_id)
                    if snapshot is None or (snapshot["status"] in {"completed", "failed", "cancelled"} and position >= latest):
                        yield "event: end\ndata: {}\n\n"
                        return
                    if time.monotonic() - last_beat >= 15:
                        yield ": keep-alive\n\n"
                        last_beat = time.monotonic()
                    await asyncio.sleep(0.35)

            return StreamingResponse(
                stream(),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )

        @app.post("/api/workflow/runs/{run_id}/cancel")
        def workflow_run_cancel(run_id: str):
            if not workflow.cancel(run_id):
                raise HTTPException(status_code=404, detail="Workflow run not found.")
            return {"run_id": run_id, "status": "cancellation_requested"}

        def _studio_state_dir() -> Path:
            """Studio history files must not sit directly in the workspaces
            root: the Deepy WorkspaceStore treats every workspaces/*.json as
            a workspace manifest and refuses to start otherwise (found the
            hard way - a persisted studio_jobs.json crashed wgp.py in Safe
            Mode). Everything lives in the studio subdirectory instead."""
            config = self.server_config if isinstance(self.server_config, dict) else {}
            workspaces = config.get("workspaces_dir") or str(Path(__file__).resolve().parents[2] / "workspaces")
            return Path(workspaces) / "studio"

        def _migrate_legacy_history(name: str) -> None:
            """1.5.0/1.6.0 wrote history next to the workspace manifests; move
            those files into the studio subdirectory on first serve."""
            config = self.server_config if isinstance(self.server_config, dict) else {}
            workspaces = config.get("workspaces_dir") or str(Path(__file__).resolve().parents[2] / "workspaces")
            legacy = Path(workspaces) / name
            if not legacy.is_file():
                return
            target_dir = _studio_state_dir()
            target_dir.mkdir(parents=True, exist_ok=True)
            try:
                os.replace(legacy, target_dir / name)
            except OSError:
                pass  # a stale history file must not break serving

        def _jobs_history_path() -> Path:
            return _studio_state_dir() / "studio_jobs.json"

        _jobs_history_lock = threading.Lock()

        def _persist_finished_jobs() -> None:
            """V4.4: terminal jobs survive host restarts (bounded to 50).
            Writes are atomic (tmp + os.replace) and serialized with the same
            lock the read path uses."""
            with _jobs_history_lock:
                try:
                    with jobs_lock:
                        terminal = {"completed", "failed", "cancelled"}
                        records = [record.snapshot() for record in jobs.values()
                                   if record.snapshot()["status"] in terminal]
                    try:
                        disk = json.loads(_jobs_history_path().read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        disk = []
                    by_id = {item.get("id"): item for item in disk if isinstance(item, dict)}
                    for item in records:
                        by_id[item["id"]] = item
                    merged = sorted(by_id.values(), key=lambda item: item.get("created_at", 0), reverse=True)[:50]
                    target = _jobs_history_path()
                    target.parent.mkdir(parents=True, exist_ok=True)
                    tmp_file = target.with_suffix(".tmp")
                    tmp_file.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
                    os.replace(tmp_file, target)
                except Exception as exc:
                    print(f"[Studio] job history persist failed: {exc}")

        class _StoredJob:
            """Read-only view of a job restored from the on-disk history."""

            def __init__(self, snapshot: dict[str, Any]) -> None:
                self._snapshot = snapshot
                self.created_at = snapshot.get("created_at", 0)
                self.id = snapshot.get("id", "")

            def snapshot(self) -> dict[str, Any]:
                return self._snapshot

        def _runs_history_path() -> Path:
            return _studio_state_dir() / "studio_runs.json"

        _runs_history_lock = threading.Lock()

        def _persist_finished_run(record: dict[str, Any]) -> None:
            """V4.5 audit P1: terminal workflow runs survive host restarts
            (bounded to 50, atomic write, same merge-by-id strategy as the
            generation job history)."""
            with _runs_history_lock:
                try:
                    try:
                        disk = json.loads(_runs_history_path().read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        disk = []
                    by_id = {item.get("id"): item for item in disk if isinstance(item, dict)}
                    by_id[record["id"]] = record
                    merged = sorted(by_id.values(), key=lambda item: item.get("created_at", 0), reverse=True)[:50]
                    target = _runs_history_path()
                    target.parent.mkdir(parents=True, exist_ok=True)
                    tmp_file = target.with_suffix(".tmp")
                    tmp_file.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
                    os.replace(tmp_file, target)
                except Exception as exc:
                    print(f"[Studio] run history persist failed: {exc}")

        def _running_node_title(run: dict[str, Any]) -> str:
            """Title of the node a workflow run is executing right now.

            The summary payload strips the graph, so the stage a user sees must be
            resolved here, from the run's own node states plus its graph.
            """
            states = run.get("nodes") or {}
            if not isinstance(states, dict):
                return ""
            running = [node_id for node_id, state in states.items() if str(state) == "running"]
            if not running:
                return ""
            graph = run.get("graph") or {}
            titles = {
                node.get("id"): node.get("title") or node.get("type")
                for node in (graph.get("nodes") or []) if isinstance(node, dict)
            }
            return str(titles.get(running[0]) or "")

        @app.get("/api/tasks")
        def list_tasks(summary: bool = False):
            """V4.5 audit P1: single registry for both task kinds - direct
            generation jobs and workflow runs - with a common shape, so the
            Queue page is one honest history instead of two silos."""
            tasks: list[dict[str, Any]] = []
            with _jobs_history_lock:
                with jobs_lock:
                    memory_jobs = {record.id: record.snapshot(include_settings=False) for record in jobs.values()}
                try:
                    disk_jobs = json.loads(_jobs_history_path().read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    disk_jobs = []
                seen: set[str] = set()
                for snapshot in list(memory_jobs.values()) + [
                    item for item in (disk_jobs if isinstance(disk_jobs, list) else [])
                    if isinstance(item, dict) and item.get("id") not in memory_jobs
                ]:
                    seen.add(snapshot["id"])
                    tasks.append({
                        "id": snapshot.get("id"),
                        "kind": "generation",
                        "status": snapshot.get("status") or "queued",
                        "name": snapshot.get("model_type") or "Generation",
                        "progress": snapshot.get("progress", 0),
                        "message": snapshot.get("message") or snapshot.get("prompt") or "",
                        "phase": snapshot.get("phase") or "",
                        "outputs": snapshot.get("generated_files") or [],
                        "errors": snapshot.get("errors") or [],
                        "created_at": snapshot.get("created_at", 0),
                    })
            with _runs_history_lock:
                memory_runs = {run["id"]: run for run in workflow.all_runs()}
                try:
                    disk_runs = json.loads(_runs_history_path().read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    disk_runs = []
                for item in (disk_runs if isinstance(disk_runs, list) else []):
                    if isinstance(item, dict) and item.get("id") not in memory_runs:
                        memory_runs[item["id"]] = item
                for run in memory_runs.values():
                    if run.get("id") in seen:
                        continue
                    if run.get("engine") == "studio-native":
                        continue  # native runs are merged from their own runner below
                    tasks.append({
                        "id": run.get("id"),
                        "kind": "workflow",
                        "status": run.get("status") or "running",
                        "name": run.get("name") or "Workflow",
                        "progress": run.get("progress", 0),
                        "message": run.get("message") or "",
                        "phase": run.get("phase") or _running_node_title(run),
                        "outputs": run.get("outputs") or [],
                        "errors": run.get("errors") or [],
                        "has_graph": bool(run.get("graph")),
                        **({"engine": run["engine"]} if run.get("engine") else {}),
                        **({} if summary else {"graph": run.get("graph")}),
                        "created_at": run.get("created_at", 0),
                    })
            if graph_runner is not None:
                native_seen = {item.get("id") for item in tasks if item.get("kind") == "workflow"}
                for run in graph_runner.all_runs(limit=50):
                    if run.get("id") in native_seen:
                        continue
                    native_seen.add(run.get("id"))
                    tasks.append({
                        "id": run.get("id"),
                        "kind": "workflow",
                        "engine": "studio-native",
                        "status": run.get("status") or "running",
                        "name": run.get("name") or "Workflow",
                        "progress": run.get("progress", 0),
                        "message": run.get("message") or "",
                        "phase": run.get("phase") or _running_node_title(run),
                        "outputs": run.get("outputs") or [],
                        "errors": run.get("errors") or [],
                        "has_graph": bool(run.get("graph")),
                        **({} if summary else {"graph": run.get("graph")}),
                        "created_at": run.get("created_at", 0),
                    })
            terminal = {"completed", "failed", "cancelled"}
            tasks.sort(key=lambda item: (item["status"] not in terminal, item.get("created_at", 0)), reverse=True)
            for task in tasks[:50]:
                task["media"] = [
                    {"id": media_id_for(path), "name": os.path.basename(path)}
                    for path in task["outputs"] if isinstance(path, str) and path
                ]
            return tasks[:50]

        def _run_with_graph(task_id: str):
            run = graph_runner.run_record(task_id) if graph_runner is not None else None
            if run is None:
                run = workflow.run_record(task_id)
            if run is None:
                with _runs_history_lock:
                    try:
                        disk = json.loads(_runs_history_path().read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        disk = []
                if isinstance(disk, list):
                    run = next((item for item in disk if isinstance(item, dict) and item.get("id") == task_id), None)
            if not run or not isinstance(run.get("graph"), dict):
                raise HTTPException(status_code=404, detail="Workflow snapshot is unavailable.")
            return run

        @app.get("/api/tasks/{task_id}/graph")
        def task_graph(task_id: str):
            return _run_with_graph(task_id)["graph"]

        def _start_native_graph_run(graph, inputs):
            if graph_runner is None:
                raise HTTPException(status_code=503, detail="Studio native graph engine is not initialized.")
            try:
                return graph_runner.start_run(graph, inputs)
            except GraphSessionUnavailableError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except GraphRunLimitError as exc:
                raise HTTPException(status_code=429, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        @app.post("/api/tasks/{task_id}/repeat")
        def task_repeat(task_id: str):
            run = _run_with_graph(task_id)
            if run.get("status") not in {"completed", "failed", "cancelled"}:
                raise HTTPException(status_code=409, detail="Wait for the active workflow to finish before repeating it.")
            if run.get("engine") == "studio-native":
                return _start_native_graph_run(run["graph"], run.get("inputs"))
            return start_workflow(run["graph"], run.get("inputs") or [])

        @app.get("/api/jobs")
        def list_jobs():
            with _jobs_history_lock:
                with jobs_lock:
                    records = list(jobs.values())
                    memory_ids = {record.id for record in records}
                try:
                    disk = json.loads(_jobs_history_path().read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    disk = []
                for item in disk if isinstance(disk, list) else []:
                    if isinstance(item, dict) and item.get("id") not in memory_ids:
                        records.append(_StoredJob(item))
            records.sort(key=lambda item: item.created_at, reverse=True)
            return [record.snapshot() for record in records[:50]]

        async def _start_job(settings: dict) -> dict[str, Any]:
            """Validate and submit one settings payload; shared by submit and
            repeat-with-the-same-settings."""
            model_type = str(settings.get("model_type") or "").strip()
            if not model_type:
                raise HTTPException(status_code=400, detail="settings.model_type is required.")

            session = session_or_503()
            model_def = await run_in_threadpool(session.get_model_def, model_type)
            if model_def is None:
                raise HTTPException(status_code=400, detail=f"Unknown model_type: {model_type}")
            prompt = str(settings.get("prompt") or "")
            job_id = uuid.uuid4().hex
            record = _JobRecord(job_id, model_type, prompt)
            record.settings = copy.deepcopy(settings)
            with jobs_lock:
                terminal = {"completed", "failed", "cancelled"}
                finished = [
                    key for key, value in sorted(jobs.items(), key=lambda pair: pair[1].created_at)
                    if value.snapshot()["status"] in terminal
                ]
                for key in finished[: max(0, len(jobs) - 49)]:
                    jobs.pop(key, None)
                active_count = sum(
                    value.snapshot()["status"] not in terminal
                    for value in jobs.values()
                )
                if active_count >= 50:
                    raise HTTPException(status_code=429, detail="WanGP Studio already has 50 queued or running jobs.")
                jobs[job_id] = record

            record.status = "queued"
            record.message = "Waiting in WanGP queue"
            record.emit("queued", {"job_id": job_id, "model_type": model_type})
            try:
                job = await run_in_threadpool(
                    session.submit_task,
                    settings,
                    callbacks=_StudioCallbacks(record),
                )
            except Exception as exc:
                with record._lock:
                    record.status = "failed"
                    record.errors.append(str(exc))
                    record.message = str(exc)
                    record.updated_at = time.time()
                record.emit("error", {"message": str(exc)})
                # a synchronous submit failure is terminal too: without this
                # the failed job never reaches the persisted history and
                # vanishes from the Queue after a restart (audit P2)
                _persist_finished_jobs()
                raise
            with record._lock:
                record.session_job = job

            def collect_result():
                try:
                    result = job.result()
                    # Index produced files synchronously before publishing the terminal
                    # status or notifying SSE listeners: ordinary refresh() rescans in a
                    # background thread, so a single cache invalidation right after
                    # `complete` would otherwise read the pre-scan snapshot.
                    for output_path in list(result.generated_files or []):
                        if isinstance(output_path, str) and output_path:
                            try:
                                media_index.index_file(output_path)
                            except Exception:
                                pass  # non-fatal: the next scheduled rescan reconciles
                    with record._lock:
                        record.generated_files = list(result.generated_files or [])
                        record.errors.extend(str(error) for error in (result.errors or []))
                        record.errors = _dedupe_messages(record.errors)
                        record.status = "completed" if result.success else ("cancelled" if result.cancelled else "failed")
                        record.progress = 100 if result.success else record.progress
                        record.phase = record.status
                        record.message = record.status.capitalize()
                        record.updated_at = time.time()
                    record.emit("complete", record.snapshot())
                except Exception as exc:
                    with record._lock:
                        record.status = "failed"
                        record.errors.append(str(exc))
                        record.message = str(exc)
                        record.updated_at = time.time()
                    record.emit("error", {"message": str(exc)})
                finally:
                    # SessionJob may retain GenerationResult artifacts (including large tensors).
                    # Drop the handle once completion has been reduced to lightweight metadata.
                    with record._lock:
                        record.session_job = None
                    record.emit("closed", {"job_id": job_id})
                    _persist_finished_jobs()

            threading.Thread(
                target=collect_result,
                name=f"WanGP-Studio-{job_id[:8]}",
                daemon=True,
            ).start()
            return {"job_id": job_id, "status": record.status}

        @app.post("/api/jobs")
        async def submit_job(request: Request):
            payload = await request.json()
            settings = payload.get("settings") if isinstance(payload, dict) else None
            if not isinstance(settings, dict):
                raise HTTPException(status_code=400, detail="Request must contain a settings object.")
            return await _start_job(settings)

        @app.post("/api/jobs/{job_id}/repeat")
        async def repeat_job(job_id: str):
            with jobs_lock:
                record = jobs.get(str(job_id))
            stored_settings = None
            if record is None:
                # the job may live only in the on-disk history (host restart)
                try:
                    disk = json.loads(_jobs_history_path().read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    disk = []
                for item in disk if isinstance(disk, list) else []:
                    if isinstance(item, dict) and item.get("id") == str(job_id):
                        stored_settings = item.get("settings")
                        break
                if not isinstance(stored_settings, dict):
                    raise HTTPException(status_code=404, detail="Unknown job.")
            else:
                stored_settings = getattr(record, "settings", None)
            if not isinstance(stored_settings, dict):
                raise HTTPException(status_code=409, detail="This job has no stored settings to repeat.")
            return await _start_job(copy.deepcopy(stored_settings))
        @app.post("/api/jobs/{job_id}/cancel")
        def cancel_job(job_id: str):
            with jobs_lock:
                record = jobs.get(job_id)
            if record is None:
                raise HTTPException(status_code=404, detail="Studio job not found.")
            with record._lock:
                session_job = record.session_job
            if session_job is None:
                raise HTTPException(status_code=409, detail="Job has not been admitted by WanGP yet.")
            try:
                session_job.cancel()
                record.emit("cancel_requested", {"job_id": job_id})
                return {"job_id": job_id, "status": "cancellation_requested"}
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Could not cancel job: {exc}") from exc

        @app.get("/api/jobs/{job_id}")
        def get_job(job_id: str):
            with jobs_lock:
                record = jobs.get(job_id)
            if record is None:
                raise HTTPException(status_code=404, detail="Studio job not found.")
            return record.snapshot()

        @app.get("/api/jobs/{job_id}/events")
        async def job_events(job_id: str, request: Request):
            with jobs_lock:
                record = jobs.get(job_id)
            if record is None:
                raise HTTPException(status_code=404, detail="Studio job not found.")

            try:
                cursor = int(request.query_params.get("cursor") or request.headers.get("last-event-id") or 0)
            except ValueError:
                cursor = 0

            async def stream_events():
                position = max(0, cursor)
                last_heartbeat = time.monotonic()
                while True:
                    events, latest = record.events_after(position)
                    for event in events:
                        position = event["id"]
                        yield f"id: {position}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
                    snapshot = record.snapshot()
                    if snapshot["status"] in {"completed", "failed", "cancelled"} and position >= latest:
                        yield "event: end\ndata: {}\n\n"
                        break
                    if time.monotonic() - last_heartbeat >= 15:
                        yield ": keep-alive\n\n"
                        last_heartbeat = time.monotonic()
                    await asyncio.sleep(0.35)

            return StreamingResponse(
                stream_events(),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )

        # history files moved out of the workspaces root (they are not Deepy
        # workspace manifests - see _studio_state_dir); defined above, called
        # here so every helper already exists
        _migrate_legacy_history("studio_jobs.json")
        _migrate_legacy_history("studio_runs.json")

        # ------------------------------------------------------------------
        # Studio native graph engine (/api/graph/*) — independent of WanFlow UI.
        # ------------------------------------------------------------------
        state_dir = _studio_state_dir()
        graph_store = GraphStore(state_dir / "graphs")
        block_store = BlockStore(state_dir / "blocks")
        graph_outputs_dir = state_dir / "graph_outputs"
        graph_outputs_dir.mkdir(parents=True, exist_ok=True)

        def _index_graph_output(path: str) -> None:
            try:
                media_index.index_file(path)
            except Exception:
                pass

        graph_runner = GraphRunner(
            self,
            output_root=graph_outputs_dir,
            session_provider=lambda: self._get_session(),
            on_finished=lambda record: _persist_finished_run(record),
            on_output_file=lambda path: _index_graph_output(path),
        )

        def _graph_model_defs() -> dict[str, dict[str, Any]] | None:
            try:
                session = self._get_session()
            except Exception:
                return None
            try:
                defs = session.list_model_defs(limit=500)
                out = {}
                for item in defs if isinstance(defs, list) else []:
                    if isinstance(item, dict) and item.get("model_type"):
                        out[str(item["model_type"])] = item
                return out or None
            except Exception:
                return None

        def _graph_models_for_catalog() -> list[dict[str, Any]]:
            try:
                session = self._get_session()
            except Exception:
                return []
            out: list[dict[str, Any]] = []
            try:
                metas = session.list_model_metadata(include_availability=True, limit=200)
            except Exception:
                metas = []
            for meta in metas if isinstance(metas, list) else []:
                if not isinstance(meta, dict):
                    continue
                mt = str(meta.get("model_type") or "")
                if not mt:
                    continue
                native = []
                try:
                    md = session.get_model_def(mt)
                    native = build_native_settings(md) if isinstance(md, dict) else []
                except Exception:
                    native = []
                res_choices: list[dict[str, Any]] = []
                try:
                    defaults = session.get_default_settings(mt) if hasattr(session, "get_default_settings") else {}
                    res_choices = [
                        {"label": str(lbl), "value": val}
                        for lbl, val in (build_resolution_choices(
                            getattr(self, "get_resolution_choices", None),
                            defaults.get("resolution") if isinstance(defaults, dict) else None,
                            None,
                        ) or [])
                    ]
                except Exception:
                    res_choices = []
                out.append({
                    "model_type": mt,
                    "name": meta.get("name") or mt,
                    "family": meta.get("family"),
                    "main_output": meta.get("main_output"),
                    "inputs": meta.get("inputs"),
                    "media_inputs": meta.get("media_inputs"),
                    "capabilities": meta.get("capabilities"),
                    "native_settings": native,
                    "resolution_choices": res_choices,
                })
            return out

        @app.get("/api/graph/status")
        def graph_status():
            return {
                "state": "available",
                "engine": "studio-native",
                "schema": GRAPH_SCHEMA,
                "version": 1,
                "node_types_v1": sorted(V1_NODE_TYPES),
                "node_types_deferred": sorted(DEFERRED_NODE_TYPES),
            }

        @app.get("/api/graph/catalog")
        def graph_catalog():
            type_descriptions = []
            from .graph.ir import ALL_KNOWN_NODE_TYPES, default_title
            for ntype in sorted(V1_NODE_TYPES):
                sample_ports = node_ports({"type": ntype, "params": {}}, None)
                type_descriptions.append({
                    "type": ntype,
                    "title": default_title(ntype),
                    "category": (
                        "input" if ntype in INPUT_NODE_TYPES
                        else "generation" if ntype in GENERATION_NODE_TYPES
                        else "config" if ntype in CONFIG_NODE_TYPES
                        else "text"
                    ),
                    "available": True,
                    "ports": sample_ports,
                })
            for ntype in sorted(DEFERRED_NODE_TYPES):
                type_descriptions.append({
                    "type": ntype,
                    "title": default_title(ntype),
                    "category": "deferred",
                    "available": False,
                    "deferred": True,
                    "reason": DEFERRED_NODE_REASONS.get(ntype, "Deferred to a later release."),
                    "ports": {},
                })
            return {
                "schema": GRAPH_SCHEMA,
                "version": 1,
                "node_types": type_descriptions,
                "models": _graph_models_for_catalog(),
                "blocks": block_store.list(),
            }

        @app.get("/api/graph/workflows")
        def graph_workflows_list():
            return graph_store.list()

        @app.get("/api/graph/workflows/{slug}")
        def graph_workflows_load(slug: str):
            try:
                record = graph_store.load(slug)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            if record is None:
                raise HTTPException(status_code=404, detail=f"Graph '{slug}' not found.")
            return record

        @app.post("/api/graph/workflows")
        async def graph_workflows_save(request: Request):
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
            name = payload.get("name") if isinstance(payload, dict) else None
            try:
                return graph_store.save(graph, name=str(name) if name else None)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        @app.put("/api/graph/workflows/{slug}")
        async def graph_workflows_update(slug: str, request: Request):
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
            # Validate slug strictly for overwrite-by-slug.
            from .graph.store import _SAFE_SLUG_RE
            if not _SAFE_SLUG_RE.match(str(slug)):
                raise HTTPException(status_code=400, detail=f"Invalid slug '{slug}'.")
            try:
                return graph_store.save(graph, name=payload.get("name"), slug=slug)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        @app.delete("/api/graph/workflows/{slug}")
        def graph_workflows_delete(slug: str):
            try:
                ok = graph_store.delete(slug)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            if not ok:
                raise HTTPException(status_code=404, detail=f"Graph '{slug}' not found.")
            return {"deleted": slug}

        @app.get("/api/graph/workflows/{slug}/export")
        def graph_workflows_export(slug: str, format: str = "studio"):
            try:
                record = graph_store.load(slug)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            if record is None:
                raise HTTPException(status_code=404, detail=f"Graph '{slug}' not found.")
            fmt = (format or "studio").strip().lower()
            data = record["graph"] if fmt == "studio" else export_comfyui_ui(record["graph"]) if fmt == "comfyui" else None
            if data is None:
                raise HTTPException(status_code=400, detail="format must be 'studio' or 'comfyui'.")
            return Response(
                content=json.dumps(data, ensure_ascii=False, indent=2),
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{slug}.{fmt}.json"'},
            )

        @app.post("/api/graph/import")
        async def graph_import(request: Request):
            body = await request.json()
            if not isinstance(body, dict):
                raise HTTPException(status_code=422, detail={"message": "Import body must be a JSON object.", "report": {}})
            inner_graph = body.get("graph")
            use_inner = (
                isinstance(inner_graph, dict)
                and not any(k in body for k in ("nodes", "links", "prompt", "schema", "class_type"))
            )
            source = inner_graph if use_inner else body
            custom_name = str(body.get("name")) if body.get("name") else None
            try:
                graph, report = import_payload(source, name=custom_name, model_defs=_graph_model_defs())
            except GraphImportError as exc:
                raise HTTPException(status_code=422, detail={"message": str(exc), "report": exc.report}) from exc
            return {"graph": graph, "report": report, "name": graph.get("name"), "node_count": len(graph.get("nodes") or [])}

        @app.post("/api/graph/validate")
        async def graph_validate(request: Request):
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
            return validate_graph(graph, _graph_model_defs())

        @app.post("/api/graph/blocks")
        async def graph_blocks_save(request: Request):
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
            try:
                return block_store.save(graph, payload.get("name"))
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        @app.delete("/api/graph/blocks/{block_id}")
        def graph_blocks_delete(block_id: str):
            try:
                ok = block_store.delete(block_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            if not ok:
                raise HTTPException(status_code=404, detail=f"Block '{block_id}' not found.")
            return {"deleted": block_id}

        @app.get("/api/graph/templates")
        def graph_templates():
            return build_templates()

        @app.post("/api/graph/runs")
        async def graph_runs_start(request: Request):
            payload = await request.json()
            graph = payload.get("graph") if isinstance(payload, dict) else None
            if not isinstance(graph, dict):
                raise HTTPException(status_code=400, detail="Request body must include a 'graph' object.")
            inputs = payload.get("inputs")
            return _start_native_graph_run(graph, inputs)

        @app.get("/api/graph/runs/{run_id}")
        def graph_runs_snapshot(run_id: str):
            assert graph_runner is not None
            snapshot = graph_runner.snapshot(run_id)
            if snapshot is None:
                raise HTTPException(status_code=404, detail="Graph run not found.")
            return snapshot

        @app.get("/api/graph/runs/{run_id}/events")
        async def graph_runs_events(run_id: str, request: Request):
            assert graph_runner is not None
            if graph_runner.snapshot(run_id) is None:
                raise HTTPException(status_code=404, detail="Graph run not found.")
            try:
                cursor = int(request.query_params.get("cursor") or request.headers.get("last-event-id") or 0)
            except ValueError:
                cursor = 0

            async def stream():
                position = max(0, cursor)
                last_beat = time.monotonic()
                while True:
                    bundle = graph_runner.events_after(run_id, position)
                    if bundle is None:
                        yield "event: end\ndata: {}\n\n"
                        return
                    events, latest = bundle
                    for event in events:
                        position = event["id"]
                        yield f"id: {position}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
                    snapshot = graph_runner.snapshot(run_id)
                    if snapshot is None or (snapshot["status"] in {"completed", "failed", "cancelled"} and position >= latest):
                        yield "event: end\ndata: {}\n\n"
                        return
                    if time.monotonic() - last_beat >= 15:
                        yield ": keep-alive\n\n"
                        last_beat = time.monotonic()
                    await asyncio.sleep(0.35)

            return StreamingResponse(
                stream(),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )

        @app.post("/api/graph/runs/{run_id}/cancel")
        def graph_runs_cancel(run_id: str):
            assert graph_runner is not None
            if not graph_runner.cancel(run_id):
                raise HTTPException(status_code=404, detail="Graph run not found.")
            return {"run_id": run_id, "status": "cancellation_requested"}

        @app.post("/api/graph/runs/{run_id}/repeat")
        def graph_runs_repeat(run_id: str):
            assert graph_runner is not None
            try:
                return graph_runner.repeat_run(run_id)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail="Graph run not found.") from exc
            except GraphRunConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            except GraphSessionUnavailableError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except GraphRunLimitError as exc:
                raise HTTPException(status_code=429, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        return app
