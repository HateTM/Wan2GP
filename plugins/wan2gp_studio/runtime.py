# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Shared runtime context, constants, and model-port helpers for WanGP Cockpit routes."""
from __future__ import annotations

import contextlib
import copy
import importlib
import os
import sys
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from .graph.ir import GENERATION_NODE_TYPES, node_ports
from .graph.native_settings import build_native_settings, build_resolution_choices
from .graph.runner import (
    GraphRunConflictError,
    GraphRunLimitError,
    GraphRunner,
    GraphSessionUnavailableError,
)
from .graph.store import BlockStore, GraphStore
from .media_index import MediaIndex
from .plugin_health import PluginHealthService, host_wan2gp_version
from .runtime_jobs import JobRecord, StudioCallbacks, StudioHistoryStore, dedupe_messages
from .submission import cleanup_vace_work_dir, prepare_engine_task, normalize_submission_settings, vace_work_dir
from .telemetry import Telemetry

_SPA_BOOT_META_MARKER = "<!--STUDIO_API_BASE_META-->"
WEB_PATH = "/cockpit"
APP_TAB_ID = "wan2gp_cockpit_app"

MEDIA_UPLOAD_MAX_BYTES = 512 * 1024 * 1024
_ILLEGAL_FILENAME_CHARACTERS = str.maketrans({character: "_" for character in '\\/:*?"<>|'})
MEDIA_MIME_TYPES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
    ".bmp": "image/bmp", ".tif": "image/tiff", ".tiff": "image/tiff",
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mkv": "video/x-matroska", ".webm": "video/webm",
    ".mov": "video/quicktime", ".avi": "video/x-msvideo",
    ".wav": "audio/wav", ".mp3": "audio/mpeg", ".flac": "audio/flac", ".ogg": "audio/ogg",
    ".opus": "audio/opus", ".m4a": "audio/mp4", ".aac": "audio/aac",
    ".wgpworld": "application/zip", ".wgpapp": "application/zip",
}

KNOWN_PLUGINS = {
    "wan2gp-status-pro": {"integration": "L2 (data)", "capabilities": ["telemetry.sources"], "license": "public-domain"},
    "models_manager": {"integration": "L2 (bundled)", "capabilities": ["models.inventory"], "license": "project"},
    "ImageSuite-Wan2GP": {"integration": "L1", "capabilities": [], "license": "WanGP-Community-2.0"},
    "wan2gp-lora-manager": {"integration": "L1", "capabilities": [], "license": "none"},
    "wan2gp-queue-editor": {"integration": "L1", "capabilities": [], "license": "none"},
}

#: Injected into the WanGP UI to perform ``?studio_sendto=<handoff id>`` tab hand-offs.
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
    const response = await fetch("cockpit/api/sendto/" + encodeURIComponent(handoffId), {credentials: "same-origin"});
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
      toast("Send to plugin: this hand-off is no longer pending. Send it again from Cockpit.", true);
      dropTokenFromAddress();
      return;
    }
    const handoff = info.handoff || {};
    const element = await waitFor(() => field("studio_sendto_token"));
    const trigger = await waitFor(() => button("studio_sendto_trigger"));
    if(!element || !trigger){
      toast("Send to plugin: the WanGP bridge is not installed. Restart WanGP after updating Cockpit.", true);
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
      toast("Send to plugin: WanGP did not accept the frame. Retry from Cockpit.", true);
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


@contextlib.contextmanager
def graph_run_errors():
    """Turn the exceptions of a ``GraphRunner`` call into their HTTP responses."""
    try:
        yield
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


def render_spa_html(index_path: Path, api_base: str) -> str:
    import html as _html

    text = index_path.read_text(encoding="utf-8")
    meta = f'<meta name="studio-api-base" content="{_html.escape(api_base, quote=True)}">'
    if _SPA_BOOT_META_MARKER in text:
        return text.replace(_SPA_BOOT_META_MARKER, meta, 1)
    if "</head>" in text:
        return text.replace("</head>", f"  {meta}\n</head>", 1)
    return meta + text


def safe_upload_name(filename: str, extension: str) -> str:
    name = os.path.basename((filename or "").replace("\\", "/"))
    stem = os.path.splitext(name)[0] or "upload"
    stem = stem.translate(_ILLEGAL_FILENAME_CHARACTERS)
    stem = "".join(character for character in stem if ord(character) >= 32).strip(" .")
    if not stem:
        stem = "upload"
    return stem[:120] + extension


def reserve_destination(directory: str, name: str) -> str:
    """Atomically claim the first free file name so parallel uploads never overwrite each other."""
    stem, extension = os.path.splitext(name)
    counter = 0
    while True:
        filename = name if counter == 0 else f"{stem} ({counter}){extension}"
        candidate = os.path.join(directory, filename)
        try:
            handle = os.open(candidate, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            counter += 1
            continue
        os.close(handle)
        return candidate


def merge_model_meta(model_def: dict[str, Any] | None, meta: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(model_def, dict):
        return None
    merged = dict(model_def)
    if isinstance(meta, dict) and isinstance(meta.get("media_inputs"), dict):
        existing_meta = dict(merged.get("metadata")) if isinstance(merged.get("metadata"), dict) else {}
        existing_mi = dict(existing_meta.get("media_inputs")) if isinstance(existing_meta.get("media_inputs"), dict) else {}
        for kind, values in meta["media_inputs"].items():
            if isinstance(values, dict):
                cur = dict(existing_mi.get(kind)) if isinstance(existing_mi.get(kind), dict) else {}
                for key, value in values.items():
                    cur.setdefault(key, value)
                existing_mi[kind] = cur
        existing_meta["media_inputs"] = existing_mi
        merged["metadata"] = existing_meta
    return merged


def model_ports_by_node_type(
    mt: str,
    model_def: dict[str, Any] | None,
    main_output: Any,
) -> dict[str, dict[str, Any]]:
    if isinstance(main_output, str):
        outputs = [main_output.strip().lower()] if main_output.strip() else []
    elif isinstance(main_output, (list, tuple, set)):
        outputs = [str(v).strip().lower() for v in main_output if str(v or "").strip()]
    else:
        outputs = []
    if not outputs and isinstance(model_def, dict):
        if model_def.get("audio_only"):
            outputs = ["audio"]
        elif model_def.get("image_outputs"):
            outputs = ["image"]
        elif model_def.get("v2i_switch_supported") or model_def.get("inpaint_support"):
            outputs = ["image", "video"]
    node_types: list[str] = []
    if "image" in outputs:
        node_types.extend(["generate_image", "edit_image", "inpaint_image"])
    if "video" in outputs:
        node_types.extend(["generate_video", "edit_video", "inpaint_video"])
    if "audio" in outputs:
        node_types.append("generate_audio")
    if not node_types:
        node_types = sorted(GENERATION_NODE_TYPES)
    defs_map = {mt: model_def} if isinstance(model_def, dict) else None
    return {
        ntype: node_ports({"type": ntype, "params": {"model_type": mt}}, defs_map)
        for ntype in node_types
    }


class StudioRuntime:
    """Long-lived services and state backing a WanGP Cockpit FastAPI app instance."""

    def __init__(self, plugin: Any) -> None:
        self.plugin = plugin
        self.spa_dir = Path(__file__).resolve().parent / "web" / "spa"
        self.spa_assets_dir = self.spa_dir / "assets"
        self.jobs: dict[str, JobRecord] = {}
        self.jobs_lock = threading.Lock()
        self.media_index = MediaIndex(plugin._media_roots)
        self.history = StudioHistoryStore(plugin, self.jobs, self.jobs_lock)
        self.history.migrate_legacy_history("studio_jobs.json")
        self.history.migrate_legacy_history("studio_runs.json")
        self.plugin_health = PluginHealthService(
            lambda: plugin._plugins_root(),
            wangp_version=lambda: host_wan2gp_version(str(Path(__file__).resolve().parents[2])),
        )
        self._warm_thumbnails()

        state_dir = self.history.state_dir()
        self.vace_work_dir = vace_work_dir(state_dir)
        cleanup_vace_work_dir(self.vace_work_dir)
        self.graph_store = GraphStore(state_dir / "graphs")
        self.block_store = BlockStore(state_dir / "blocks")
        self.graph_outputs_dir = state_dir / "graph_outputs"
        self.graph_outputs_dir.mkdir(parents=True, exist_ok=True)
        self.graph_runner = GraphRunner(
            plugin,
            output_root=self.graph_outputs_dir,
            session_provider=lambda: plugin._get_session(),
            on_finished=lambda record: self.history.persist_finished_run(record),
            on_output_file=self.index_graph_output,
            history_provider=self.history.read_disk_runs,
        )
        self.telemetry = Telemetry(
            jobs_provider=lambda: [record.snapshot() for record in list(self.jobs.values())],
            workflow_provider=lambda: self.graph_runner.all_runs(limit=50),
        )
        plugin.get_graph_model_defs = self.graph_model_defs

    @staticmethod
    def _warm_thumbnails() -> None:
        def _run() -> None:
            try:
                importlib.import_module("shared.deepy.thumbnails")
            except Exception:
                pass

        threading.Thread(target=_run, name="studio-thumbnail-warmup", daemon=True).start()

    def index_graph_output(self, path: str) -> None:
        try:
            self.media_index.index_file(path)
        except Exception:
            pass

    def max_upload_bytes(self) -> int:
        mod = sys.modules.get(type(self.plugin).__module__)
        return int(getattr(mod, "MEDIA_UPLOAD_MAX_BYTES", MEDIA_UPLOAD_MAX_BYTES))

    def session_or_503(self):
        try:
            return self.plugin._get_session()
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"WanGP web session is not ready: {exc}") from exc

    def graph_model_defs(self) -> dict[str, dict[str, Any]] | None:
        try:
            session = self.plugin._get_session()
        except Exception:
            return None
        out: dict[str, dict[str, Any]] = {}
        list_defs = getattr(session, "list_model_defs", None)
        if callable(list_defs):
            try:
                defs = list_defs(limit=500)
                for item in defs if isinstance(defs, list) else []:
                    if isinstance(item, dict) and item.get("model_type"):
                        out[str(item["model_type"])] = item
            except Exception:
                pass
        if not out:
            list_meta = getattr(session, "list_model_metadata", None)
            get_def = getattr(session, "get_model_def", None)
            if callable(list_meta):
                try:
                    metas = list_meta(limit=500)
                except Exception:
                    metas = []
                for meta in metas if isinstance(metas, list) else []:
                    if not isinstance(meta, dict) or not meta.get("model_type"):
                        continue
                    mt = str(meta["model_type"])
                    md = None
                    if callable(get_def):
                        try:
                            md = get_def(mt)
                        except Exception:
                            md = None
                    if not isinstance(md, dict):
                        md = {"model_type": mt}
                    else:
                        md = dict(md)
                        md.setdefault("model_type", mt)
                    merged = merge_model_meta(md, meta)
                    if merged is not None:
                        out[mt] = merged
        return out or None

    def graph_models_for_catalog(self) -> list[dict[str, Any]]:
        try:
            session = self.plugin._get_session()
        except Exception:
            return []
        all_defs = self.graph_model_defs() or {}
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
            md = all_defs.get(mt)
            if md is None:
                try:
                    raw_md = session.get_model_def(mt)
                    md = merge_model_meta(raw_md, meta) if isinstance(raw_md, dict) else None
                except Exception:
                    md = None
            else:
                md = merge_model_meta(md, meta)
            native = build_native_settings(md) if isinstance(md, dict) else []
            res_choices: list[dict[str, Any]] = []
            try:
                defaults = session.get_default_settings(mt) if hasattr(session, "get_default_settings") else {}
                res_choices = build_resolution_choices(
                    getattr(self.plugin, "get_resolution_choices", None),
                    defaults.get("resolution") if isinstance(defaults, dict) else None,
                    md if isinstance(md, dict) else {},
                )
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
                "ports_by_node": model_ports_by_node_type(mt, md, meta.get("main_output")),
            })
        return out

    def start_native_graph_run(
        self,
        graph: dict[str, Any],
        inputs: Any,
        *,
        reuse_cached: bool = False,
        up_to: str | None = None,
    ) -> dict[str, Any]:
        """Start a run; ``reuse_cached`` lets unchanged nodes take earlier outputs, ``up_to`` stops it at a node."""
        with graph_run_errors():
            return self.graph_runner.start_run(graph, inputs, reuse_cached=reuse_cached, up_to=up_to)

    def retry_native_graph_run(
        self,
        run_id: str,
        graph: dict[str, Any] | None,
        inputs: Any,
        *,
        reuse_cached: bool = False,
    ) -> dict[str, Any]:
        with graph_run_errors():
            return self.graph_runner.retry_run(run_id, graph, inputs, reuse_cached=reuse_cached)

    def run_with_graph(self, task_id: str) -> dict[str, Any]:
        run = self.graph_runner.run_record(task_id)
        if run is None:
            run = next(
                (item for item in self.history.read_disk_runs() if item.get("id") == task_id),
                None,
            )
        if not run or not isinstance(run.get("graph"), dict):
            raise HTTPException(status_code=404, detail="Workflow snapshot is unavailable.")
        return run

    async def start_job(self, settings: dict[str, Any], *, monitor=None) -> dict[str, Any]:
        """Validate and submit one generation settings payload to WanGP's active queue."""
        model_type = str(settings.get("model_type") or "").strip()
        if not model_type:
            raise HTTPException(status_code=400, detail="settings.model_type is required.")

        session = self.session_or_503()
        model_def = await run_in_threadpool(session.get_model_def, model_type)
        if model_def is None:
            raise HTTPException(status_code=400, detail=f"Unknown model_type: {model_type}")
        settings = normalize_submission_settings(settings)
        if "_cockpit_h3" in settings:
            from .h3_optimizer import preview
            from .h3_metrics import Monitor
            settings = settings.copy()
            approval = settings.pop("_cockpit_h3")
            plan = await run_in_threadpool(preview, self, settings)
            if approval != plan["approval"]:
                raise HTTPException(409, "H3 plan changed. Refresh the preview before submitting.")
            settings.update(plan["patch"])
            monitor = Monitor(self, plan)
        prompt = str(settings.get("prompt") or "")
        job_id = uuid.uuid4().hex
        record = JobRecord(job_id, model_type, prompt)
        record.settings = copy.deepcopy(settings)
        with self.jobs_lock:
            terminal = {"completed", "failed", "cancelled"}
            finished = [
                key for key, value in sorted(self.jobs.items(), key=lambda pair: pair[1].created_at)
                if value.snapshot()["status"] in terminal
            ]
            for key in finished[: max(0, len(self.jobs) - 49)]:
                self.jobs.pop(key, None)
            active_count = sum(value.snapshot()["status"] not in terminal for value in self.jobs.values())
            if active_count >= 50:
                raise HTTPException(status_code=429, detail="WanGP Cockpit already has 50 queued or running jobs.")
            self.jobs[job_id] = record

        record.status = "queued"
        if monitor and hasattr(monitor, "bind"):
            monitor.bind(record)
        record.message = "Waiting in WanGP queue"
        record.emit("queued", {"job_id": job_id, "model_type": model_type})
        resources = contextlib.ExitStack()
        try:
            task = await run_in_threadpool(
                prepare_engine_task, settings, resources,
                model_def=model_def, work_dir=self.vace_work_dir,
            )
            job = await run_in_threadpool(session.submit_task, task, callbacks=StudioCallbacks(record, monitor))
        except Exception as exc:
            resources.close()
            record.submit_failed = True
            self.history.finish_job(record, "failed", error=str(exc))
            if monitor:
                await run_in_threadpool(monitor.finish, "failed", str(exc))
            raise
        with record._lock:
            record.session_job = job

        def collect_result() -> None:
            try:
                result = job.result()
                for output_path in list(result.generated_files or []):
                    if isinstance(output_path, str) and output_path:
                        try:
                            self.media_index.index_file(output_path)
                        except Exception:
                            pass
                with record._lock:
                    record.generated_files = list(result.generated_files or [])
                    record.errors.extend(str(error) for error in (result.errors or []))
                    record.errors = dedupe_messages(record.errors)
                status = "completed" if result.success else ("cancelled" if result.cancelled else "failed")
            except Exception as exc:
                self.history.finish_job(record, "failed", error=str(exc))
            else:
                self.history.finish_job(record, status)
            finally:
                resources.close()
                if monitor:
                    monitor.finish(record.status, record.errors)

        threading.Thread(target=collect_result, name=f"WanGP-Cockpit-{job_id[:8]}", daemon=True).start()
        return {"job_id": job_id, "status": record.snapshot(include_settings=False)["status"]}
