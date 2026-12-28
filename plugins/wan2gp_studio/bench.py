"""Video model benchmark recipes and read-only import of local P3 measurements."""
from __future__ import annotations

import csv
import json
import re
import sys
import threading
import time
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from shared.utils import generation_overrides as generation_overrides

from .h3_checkpoint import require
from .h3_metrics import Monitor, hardware
from .h3_optimizer import digest, preview

P3 = Path(__file__).resolve().parents[2] / "work" / "p3"
MODELS = {"dasiwa": "minimax_h3_p3_dasiwa_v6_turbo_w4a8", "fast": "minimax_h3_fasth3_omni_nvfp4"}
H3_ARCHITECTURE = "minimax_h3_ref2va_pruned"
MODES = ("ti2v", "fl2v", "ref2v")
PROFILES = (0, 4, 4.5, 5)
PROMPT = """summary: A red rubber ball bounces on a pale wooden floor in a quiet sunlit studio.
detailed_description: [Shot 1] A locked-off low side view shows one bright red rubber ball falling from the top of the frame. It strikes the wooden floor near the center, rebounds, then makes two successively smaller bounces. The ball casts a soft moving shadow. A plain blue wall behind it, soft daylight from the left. Continuous realistic motion, no cuts.
overall_soundscape: Quiet indoor ambience. A distinct short hollow rubber thump exactly at each floor contact, progressively softer with each bounce. No voices.
non_diegetic_music: N/A"""
MEDIA_INPUT_KEYS = ("image_start", "image_end", "image_refs", "image_guide", "image_mask",
                    "video_guide", "video_guide2", "video_guide3", "video_mask", "video_source",
                    "audio_guide", "audio_guide2", "audio_guide3", "audio_source", "custom_guide")


def host_module():
    return sys.modules.get("wgp") or sys.modules.get("__main__")


def choice_values(choice_def):
    if not isinstance(choice_def, dict):
        return []
    values = []
    for choice in choice_def.get("choices", []) or []:
        if isinstance(choice, (list, tuple)):
            values.append(str(choice[1] if len(choice) > 1 else choice[0] if choice else "") or "")
        else:
            values.append(str(choice or ""))
    values.extend(str(value or "") for value in choice_def.get("selection", []) or [])
    default = choice_def.get("default", None)
    if default is not None:
        values.append(str(default or ""))
    return values


def _metadata_for(model_def):
    model_def = model_def or {}
    if isinstance(model_def.get("metadata"), dict):
        return model_def["metadata"]
    if "media_inputs" in model_def or "capabilities" in model_def:
        return model_def
    return {}


def modes_for_def(model_def):
    metadata = _metadata_for(model_def)
    image = ((metadata.get("media_inputs") or {}).get("image") or {}) if metadata else {}
    if isinstance(image, dict) and image:
        has_start = bool(image.get("start"))
        has_end = bool(image.get("end"))
        caps = metadata.get("capabilities") if isinstance(metadata.get("capabilities"), dict) else {}
        has_ref = bool(image.get("reference") or caps.get("reference_images"))
    else:
        model_def = model_def or {}
        allowed = str(model_def.get("image_prompt_types_allowed") or "")
        has_start = "S" in allowed
        has_end = "E" in allowed or bool(model_def.get("end_frames_always_enabled", False))
        values = choice_values(model_def.get("image_ref_choices")) + choice_values(model_def.get("guide_custom_choices"))
        has_ref = any("I" in value and "F" not in value for value in values)
    modes = ["ti2v"]
    if has_start and has_end:
        modes.append("fl2v")
    if has_ref:
        modes.append("ref2v")
    return modes


def supports_start_image(model_def):
    metadata = _metadata_for(model_def)
    image = ((metadata.get("media_inputs") or {}).get("image") or {}) if metadata else {}
    if isinstance(image, dict) and image:
        return bool(image.get("start"))
    return "S" in str((model_def or {}).get("image_prompt_types_allowed") or "")


def reference_flag(model_def):
    metadata = _metadata_for(model_def)
    setting = ((metadata.get("setting_values") or {}).get("video_prompt_type") or {}) if metadata else {}
    values = []
    for key in ("image_ref_choices", "guide_custom_choices"):
        definition = setting.get(key) if isinstance(setting, dict) else None
        if isinstance(definition, dict):
            for choice in definition.get("choices", []) or []:
                if isinstance(choice, dict):
                    values.append(str(choice.get("value") or ""))
                elif isinstance(choice, (list, tuple)) and len(choice) > 1:
                    values.append(str(choice[1] or ""))
                else:
                    values.append(str(choice or ""))
            values.extend(str(value or "") for value in definition.get("selection", []) or [])
    if not values:
        model_def = model_def or {}
        values = choice_values(model_def.get("image_ref_choices")) + choice_values(model_def.get("guide_custom_choices"))
    candidates = [value for value in values if "I" in value and "F" not in value]
    for preferred in ("I", "KI"):
        if preferred in candidates:
            return preferred
    if candidates:
        return candidates[0]
    forced = str(setting.get("forced") or (model_def or {}).get("set_video_prompt_type") or "")
    return forced if "I" in forced else "I"


def mode_for(request, model_def):
    mode = request.get("mode", "ti2v")
    if mode in (None, ""):
        mode = "ti2v"
    if not isinstance(mode, str) or mode not in MODES:
        raise HTTPException(422, "Select a valid test mode: ti2v, fl2v or ref2v")
    supported = modes_for_def(model_def)
    if mode not in supported:
        name = (model_def or {}).get("name") or (model_def or {}).get("model_type") or "This model"
        raise HTTPException(422, f"{name} supports these test modes: {', '.join(supported)}")
    return mode


def _draw_scene(width, height, ball_y, radius, reference=False):
    from PIL import Image, ImageDraw
    scale = 2
    w, h = width * scale, height * scale
    img = Image.new("RGB", (w, h), (64, 104, 164))
    draw = ImageDraw.Draw(img)
    horizon = int(h * 0.62)
    for i in range(8):
        y0, y1 = int(horizon * i / 8), int(horizon * (i + 1) / 8)
        shade = 0.94 + 0.08 * i / 7
        draw.rectangle([0, y0, w, y1], fill=(int(64 * shade), int(104 * shade), int(164 * shade)))
    for i in range(10):
        y0 = horizon + (h - horizon) * i // 10
        y1 = horizon + (h - horizon) * (i + 1) // 10
        t = i / 9
        draw.rectangle([0, y0, w, y1], fill=(int(214 - 16 * t), int(193 - 18 * t), int(158 - 20 * t)))
    for i in range(1, 8):
        y = horizon + (h - horizon) * i // 8
        draw.line([(0, y), (w, y)], fill=(176, 153, 120), width=max(1, scale))
    for i in range(1, 6):
        x = w * i // 6
        draw.line([(x, horizon), (x - int((x - w / 2) * 0.15), h)], fill=(188, 165, 132), width=max(1, scale))
    draw.rectangle([0, horizon - 14 * scale, w, horizon + 6 * scale], fill=(235, 226, 208))
    draw.line([(0, horizon + 6 * scale), (w, horizon + 6 * scale)], fill=(154, 140, 118), width=scale)
    cx, cy = w // 2, int(ball_y * scale)
    r = int(radius * scale)
    shadow_y = min(h - 2 * scale, cy + int(r * 1.05) if reference else int(horizon + (h - horizon) * 0.55))
    shadow_w = int(r * 1.5)
    draw.ellipse([cx - shadow_w, shadow_y - int(r * 0.18), cx + shadow_w, shadow_y + int(r * 0.24)],
                 fill=(170, 147, 116))
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(213, 32, 38), outline=(134, 18, 24), width=max(2, 2 * scale))
    draw.ellipse([cx - int(r * 0.62), cy - int(r * 0.68), cx - int(r * 0.12), cy - int(r * 0.18)],
                 fill=(247, 112, 106))
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    return img.resize((width, height), resampling)


def benchmark_media(rt):
    folder = rt.history.state_dir() / "bench-media"
    folder.mkdir(parents=True, exist_ok=True)
    paths = {name: folder / name for name in ("start.png", "end.png", "reference.png")}
    if not all(path.is_file() and path.stat().st_size > 0 for path in paths.values()):
        specs = {
            "start.png": (96, 58, False),
            "end.png": (352, 58, False),
            "reference.png": (272, 108, True),
        }
        for name, (ball_y, radius, reference) in specs.items():
            image = _draw_scene(832, 480, ball_y, radius, reference=reference)
            tmp = paths[name].with_suffix(".tmp")
            image.save(tmp, format="PNG")
            tmp.replace(paths[name])
    return {name: path.resolve() for name, path in paths.items()}


def apply_mode(rt, settings, model_def, mode, defaults=None):
    for key in MEDIA_INPUT_KEYS:
        settings[key] = None
    settings["image_prompt_type"] = ""
    settings["video_prompt_type"] = ""
    settings["audio_prompt_type"] = ""
    if mode == "ti2v":
        default_type = str((defaults or {}).get("image_prompt_type") or "")
        if "S" in default_type and supports_start_image(model_def):
            media = benchmark_media(rt)
            settings["image_start"] = str(media["start.png"])
            settings["image_prompt_type"] = "S"
    elif mode == "fl2v":
        media = benchmark_media(rt)
        settings["image_start"] = str(media["start.png"])
        settings["image_end"] = str(media["end.png"])
        settings["image_prompt_type"] = "SE"
    elif mode == "ref2v":
        media = benchmark_media(rt)
        settings["image_refs"] = [str(media["reference.png"])]
        settings["video_prompt_type"] = reference_flag(model_def)


def attention_modes_for(model_def, host=None):
    """Attention overrides that the current host and the selected model can run."""
    model_def = model_def or {}
    host = host or host_module()
    if model_def.get("architecture") == H3_ARCHITECTURE:
        if model_def.get("fasth3"):
            return ["vsa"]
        supported = set(getattr(host, "override_attention_modes_supported", ()) or ())
        installed = set(getattr(host, "override_attention_modes_installed", ()) or ())
        if supported and installed:
            modes = [mode for mode in ("sdpa", "sageadaptative", "sage2") if mode in supported and mode in installed]
            if modes:
                return modes
        return ["sdpa", "sageadaptative", "sage2"]
    supported = set(getattr(host, "attention_modes_supported", ()) or ())
    installed = set(getattr(host, "override_attention_modes_installed", ()) or ())
    if not supported or not installed:
        return ["sdpa", "sageadaptative", "sage2"]
    modes = [mode for mode in ("sdpa", "flash", "sage", "sage2", "sage3", "sageadaptative", "sol3")
             if mode in supported and mode in installed]
    custom = model_def.get("custom_attention_modes")
    if isinstance(custom, dict):
        modes += [mode for mode in custom if isinstance(mode, str) and mode not in modes]
    return modes or ["sdpa"]


def model_id_for(value):
    if isinstance(value, str) and value in MODELS:
        return MODELS[value]
    if isinstance(value, str) and value.strip():
        return value.strip()
    raise HTTPException(422, "Select a video model")


def prompt_for(request):
    prompt = request.get("prompt", PROMPT)
    if not isinstance(prompt, str) or len(prompt) > 20000:
        raise HTTPException(422, "Prompt must be text up to 20000 characters")
    return prompt


def settings_fields(request, message):
    profile = request.get("profile")
    seed = request.get("seed", 507012)
    if type(profile) not in (int, float) or profile not in PROFILES or type(seed) is not int or not 0 <= seed <= 2147483647:
        raise HTTPException(422, message)
    return profile, seed, prompt_for(request)


def model_availability(session, model_id):
    getter = getattr(session, "get_model_availability", None)
    if not callable(getter):
        return {}
    try:
        value = getter(model_id)
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


def generic_profile(hw, settings):
    free = hw["vram_total"] - hw["vram_used"]
    ram = hw["ram_free"]
    resolution = re.fullmatch(r"(\d{1,5})[xX×](\d{1,5})", str(settings.get("resolution", "")))
    try:
        frames = float(settings.get("video_length") or 0)
    except (TypeError, ValueError):
        frames = 0
    if not 0 <= frames <= 1_000_000:
        frames = 0
    pixels = int(resolution[1]) * int(resolution[2]) if resolution else 0
    units = pixels * frames / (960 * 544 * 124) if frames and pixels else None
    reserve = 2048 + int(1536 * units) if units else 6144
    require(ram >= 2048 and free >= 2048, "Less than 2 GiB available RAM or VRAM. Free memory and refresh.")
    if ram < 6144 or free < reserve:
        profile = 5
    elif free < reserve + 2048:
        profile = 4.5
    elif ram < 10240 or units is None:
        profile = 4
    else:
        profile = 0
    return profile, reserve, "heuristic"


def h3_recipe(rt, request, session, model_id, model_def, profile, seed, prompt, mode):
    alias = request.get("model")
    attention = request.get("attention")
    fast_hint = alias == "fast" or bool(model_def.get("fasth3"))
    modes = attention_modes_for({"architecture": H3_ARCHITECTURE, "fasth3": fast_hint})
    if attention not in modes:
        raise HTTPException(422, "Invalid H3 test settings")
    settings = dict(session.get_default_settings(model_id))
    settings.update(model_type=model_id, prompt=prompt, negative_prompt="", resolution="832x480",
                    video_length=124, force_fps=24, seed=seed, num_inference_steps=8, sample_solver="euler",
                    flow_shift=12, guidance_scale=1.0, guidance_phases=1, image_prompt_type="", video_prompt_type="", audio_prompt_type="",
                    config="text_encoder=gguf_q2_k, video_vae=int8_convrot", activated_loras=[], loras_multipliers="",
                    overrides=f"memory_profile={profile}, attention_mode='{attention}'", image_mode=0,
                    repeat_generation=1, batch_size=1, prompt_enhancer="", skip_steps_cache_type="")
    apply_mode(rt, settings, model_def, mode, defaults=settings)
    plan = preview(rt, settings)
    if alias in MODELS and (plan["mode"], plan["checkpoint"]["quant"]) != (
            ("fast", "NVFP4") if alias == "fast" else ("turbo", "W4A8")):
        raise HTTPException(422, "Installed checkpoint does not match the test")
    plan["notes"].insert(0, f"Test mode: {mode.upper()}.")
    row = dict(model=model_id, model_name=plan["model"], mode=mode, profile=profile, attention=attention, seed=seed,
               suggested=plan["profile"], reserve=plan["reserve"], source="Cockpit", prompt_digest=digest(prompt))
    plan["approval"] = digest([plan["approval"], row])
    return settings, row, plan


def generic_recipe(rt, request, session, model_id, model_def):
    profile, seed, prompt = settings_fields(request, "Invalid benchmark settings")
    mode = mode_for(request, model_def)
    allowed = attention_modes_for(model_def)
    attention = request.get("attention")
    if attention in (None, ""):
        attention = allowed[0]
    if not isinstance(attention, str) or attention not in allowed:
        raise HTTPException(422, "Unsupported attention override")
    model_name = model_def.get("name") or model_id
    availability = model_availability(session, model_id)
    status = availability.get("status")
    if status == "missing":
        raise HTTPException(422, f"Model files for {model_name} are not installed in WanGP.")
    settings = dict(session.get_default_settings(model_id))
    defaults = dict(settings)
    try:
        values = generation_overrides.parse_overrides(settings.get("overrides") or "")
    except ValueError:
        values = {}
    values.update(memory_profile=profile, attention_mode=attention)
    settings.update(
        model_type=model_id, prompt=prompt, negative_prompt="", seed=seed,
        repeat_generation=1, batch_size=1, prompt_enhancer="", skip_steps_cache_type="",
        activated_loras=[], loras_multipliers="",
        overrides=generation_overrides.format_overrides(values),
    )
    apply_mode(rt, settings, model_def, mode, defaults=defaults)
    try:
        hw = hardware(rt.telemetry)
        if not hw.get("vram_total"):
            raise HTTPException(422, "GPU telemetry unavailable")
        suggested, reserve, basis = generic_profile(hw, settings)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (TypeError, KeyError, AttributeError, ArithmeticError, RuntimeError) as exc:
        raise HTTPException(422, "Unable to validate benchmark settings") from exc
    fields = ("model_type", "config", "resolution", "video_length", "num_inference_steps", "sample_solver",
              "flow_shift", "guidance_scale", "guidance_phases", "image_prompt_type", "video_prompt_type",
              "activated_loras", "loras_multipliers", "overrides", "force_fps", "batch_size")
    chunker = getattr(getattr(host_module(), "attention_kit", None), "chunker", "unknown")
    workload = digest([model_id, mode, chunker, {key: settings.get(key) for key in fields},
                       {key: hw.get(key) for key in ("gpu", "sm", "torch", "wgpkernels", "sagegp", "vram_total", "ram_total")}])
    detail = " · ".join(filter(None, [
        str(settings.get("resolution") or ""),
        f"{settings.get('video_length')} frames" if settings.get("video_length") else "",
        f"{settings.get('num_inference_steps')} steps" if settings.get("num_inference_steps") else "",
    ]))
    notes = [f"Using {model_name} default settings" + (f": {detail}." if detail else "."),
             f"Test mode: {mode.upper()}.",
             "Memory profile is a conservative heuristic; peak usage is unverified."]
    if status == "partial":
        notes.append("Some optional model files are missing; generation may be incomplete.")
    if profile in (4.5, 5) and chunker != "extreme":
        notes.append("Consider Extreme Chunker in host settings. No global setting will be changed.")
    row = dict(model=model_id, model_name=model_name, mode=mode, profile=profile, attention=attention, seed=seed,
               suggested=suggested, reserve=reserve, source="Cockpit", prompt_digest=digest(prompt))
    plan = dict(model=model_name, mode="video", hardware=hw, profile=profile, attention=attention,
                suggested=suggested, reserve=reserve, basis=basis, patch={}, notes=notes, workload=workload,
                approval=digest([digest([workload, {}, profile]), row]))
    return settings, row, plan


def recipe(rt, request):
    session = rt.session_or_503()
    model_id = model_id_for(request.get("model"))
    model_def = session.get_model_def(model_id)
    if not model_def:
        raise HTTPException(422, f"Register {model_id} in WanGP first.")
    if model_def.get("architecture") == H3_ARCHITECTURE:
        profile, seed, prompt = settings_fields(request, "Invalid H3 test settings")
        mode = mode_for(request, model_def)
        return h3_recipe(rt, request, session, model_id, model_def, profile, seed, prompt, mode)
    return generic_recipe(rt, request, session, model_id, model_def)


def auto_recipe(rt, request):
    session = rt.session_or_503()
    model_id = model_id_for(request.get("model"))
    model_def = session.get_model_def(model_id)
    if not model_def:
        raise HTTPException(422, f"Register {model_id} in WanGP first.")
    base = dict(request)
    base.update(model=model_id, attention=attention_modes_for(model_def)[0], profile=5)
    settings, row, plan = recipe(rt, base)
    chosen = row.get("suggested")
    if chosen in PROFILES and chosen != base["profile"]:
        base["profile"] = chosen
        settings, row, plan = recipe(rt, base)
    return settings, row, plan


def read_json(path):
    if path.is_file() and not path.is_symlink() and path.stat().st_size < 128 * 1024:
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def imported(folder):
    m = read_json(folder / "metrics.json")
    model = next((name for name, value in MODELS.items() if m.get("model") == value), None)
    if not model or folder.name == "probe":
        return None
    s = read_json(folder / "settings.json")
    if s.get("prompt") != PROMPT or s.get("resolution") != "832x480" or s.get("video_length") != 124:
        return None
    a = read_json(folder / "analysis.json")
    plan = m.get("plan", {})
    reason = str(m.get("plan_error") or m.get("exception") or m.get("errors") or "")
    status = "blocked" if m.get("plan_error") else "failed" if reason or m.get("success") is False else "pending"
    if m.get("success"):
        status = "completed"
    seconds = m.get("elapsed_s")
    movie = next(iter(m.get("files") or []), "")
    samples = folder / "samples.csv"
    points = []
    if samples.is_file() and not samples.is_symlink() and samples.stat().st_size < 2_000_000:
        with samples.open() as fp:
            for sample in csv.DictReader(fp):
                if sample.get("swap"):
                    points.append([float(sample["t"]), int(sample["vram_used"]), int(sample["ram_used"])])
    events = folder / "events.log"
    last = None
    if status == "pending" and events.is_file() and not events.is_symlink() and events.stat().st_size < 100000:
        for line in events.read_text(encoding="utf-8").splitlines():
            match = re.fullmatch(r"[\d.]+ (loading_model|encoding_text|inference|decoding) (\d+|None) (\d+|None)", line)
            if match:
                phase, step, total = match.groups()
                last = phase.replace("_", " ") + (f" · {step}/{total}" if total != "None" else "")
    return dict(id="p3-" + folder.name, source="P3", model=model, mode="ti2v", profile=m["profile"], attention=m["attention"],
                latest=last, updated=samples.stat().st_mtime if points else m["started"],
                seed=s["seed"], suggested=plan.get("profile"), reserve=plan.get("reserve"), stamp=m["started"],
                status=status, seconds=seconds, preview=m.get("preview_s"), file=movie,
                ram=a.get("ram_peak", max((pt[2] for pt in points), default=None)),
                vram=a.get("vram_peak", max((pt[1] for pt in points), default=None)),
                swap=a.get("swap_peak", 0) - a.get("swap_start", 0) if "swap_peak" in a else None,
                oom="out of memory" in reason.lower(), frames=a.get("frames"), audio=a.get("rms_db"),
                points=points[::max(1, len(points)//120)], multiple=a.get("multiple_red"))


def history(rt):
    rows = []
    local = rt.history.state_dir() / "h3-tests"
    for path in local.glob("*.json"):
        try:
            if re.fullmatch("[a-f0-9]{32}", path.stem):
                row = read_json(path)
                if row.get("id") == path.stem:
                    row.setdefault("mode", "ti2v")
                    rows.append(row)
        except (ValueError, OSError, AttributeError):
            continue
    for folder in P3.glob("*"):
        try:
            if (folder.is_dir() and folder.resolve().parent == P3.resolve()
                    and re.fullmatch("[a-zA-Z0-9_-]+", folder.name)):
                row = imported(folder)
                if row:
                    rows.append(row)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, csv.Error):
            continue
    return sorted(rows, key=lambda row: row["stamp"], reverse=True)[:100]


def movie_path(rt, row):
    if row["status"] != "completed" or not row.get("file"):
        return None
    path = Path(row["file"]).resolve()
    if path.suffix.lower() != ".mp4" or not path.is_file():
        return None
    if row["id"].startswith("p3-"):
        return path if path.parent == P3.resolve() / row["id"][3:] else None
    return path if rt.media_index._inside_roots(str(path)) else None


class TestMonitor(Monitor):
    def __init__(self, rt, row, plan):
        super().__init__(rt, {**plan, "profile": row["profile"]})
        self.row = row
        self.points = []
        self.record = None

    def bind(self, record):
        self.record = record
        self.submitted = time.monotonic()
        self.row.update(id=record.id, stamp=time.time())

    def preview(self):
        self.row.setdefault("preview", round(time.monotonic() - self.submitted, 3))

    def observe(self, data):
        if len(self.points) < 3600:
            self.points.append([round(time.monotonic() - self.submitted, 2), data["vram_used"],
                                data["ram_total"] - data["ram_free"]])

    def finish(self, status, errors):
        elapsed = round(time.monotonic() - self.submitted, 3)
        super().finish(status, errors)
        movie = next((p for p in self.record.generated_files if p.lower().endswith(".mp4")), "")
        self.row.update(status=status, seconds=elapsed, file=movie, points=self.points[::max(1, len(self.points)//120)],
                        ram=self.peaks[0] or None, vram=self.peaks[1] or None, swap=self.peaks[3] if self.samples else None,
                        oom=any(k in str(errors).lower() for k in ("out of memory", "outofmemory", "bad_alloc")))
        if status == "completed" and movie:
            try:
                import cv2
                cap = cv2.VideoCapture(movie)
                try:
                    self.row["frames"] = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or None
                finally:
                    cap.release()
            except Exception:
                pass
        folder = self.rt.history.state_dir() / "h3-tests"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (self.record.id + ".json")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.row), encoding="utf-8")
        tmp.replace(path)


def video_models(rt):
    session = rt.session_or_503()
    try:
        records = session.list_model_metadata(include_availability=True, main_output="video", limit=500)
    except Exception as exc:
        raise HTTPException(500, f"Could not list video models: {exc}") from exc
    host = host_module()
    items = []
    for record in records:
        model_type = record.get("model_type")
        if not model_type:
            continue
        base = record.get("base_model_type") or ""
        is_h3 = base == H3_ARCHITECTURE
        fast = False
        if is_h3:
            try:
                fast = bool((session.get_model_def(model_type) or {}).get("fasth3"))
            except Exception:
                fast = False
        availability = record.get("availability")
        status = availability.get("status") if isinstance(availability, dict) else None
        capabilities = record.get("capabilities")
        items.append(dict(
            id=model_type,
            name=record.get("name") or model_type,
            family=record.get("family_label") or record.get("family") or "",
            status=status or "unknown",
            available=status in ("available", "partial"),
            kind="h3" if is_h3 else "video",
            attention=attention_modes_for({"architecture": base, "fasth3": fast}, host),
            modes=modes_for_def(record),
            text_to_video=bool((capabilities or {}).get("text_to_video", True)) if isinstance(capabilities, dict) else True,
        ))
    items.sort(key=lambda item: (not item["available"], item["family"].lower(), item["name"].lower()))
    return dict(models=items, prompt=PROMPT, profiles=list(PROFILES), modes=list(MODES))


def register(app, rt):
    lock = threading.Lock()
    active = None

    def queue_busy():
        with rt.jobs_lock:
            return any(job.snapshot(include_settings=False)["status"] not in ("completed", "failed", "cancelled")
                       for job in rt.jobs.values())

    @app.get("/api/h3/tests")
    def list_tests():
        rows = history(rt)
        for row in rows:
            row["video"] = bool(movie_path(rt, row))
            row.pop("file", None)
        current = active
        progress = None
        if current and current.record:
            record = current.record.snapshot(include_settings=False)
            if record["status"] not in ("completed", "failed", "cancelled"):
                progress = dict(id=current.record.id, progress=record["progress"], status=record["status"],
                                phase=record["phase"], profile=current.row["profile"], model=current.row["model"],
                                model_name=current.row.get("model_name"), mode=current.row.get("mode", "ti2v"))
        return dict(rows=rows, active=progress, prompt=PROMPT)

    @app.get("/api/h3/tests/models")
    def list_models():
        return video_models(rt)

    @app.get("/api/h3/tests/{test_id}/video")
    def video(test_id: str):
        row = next((item for item in history(rt) if item["id"] == test_id), None)
        path = movie_path(rt, row) if row else None
        if not path:
            raise HTTPException(404, "Test output unavailable")
        return FileResponse(path, media_type="video/mp4")

    @app.post("/api/h3/tests/preview")
    def review(request: dict):
        _, row, plan = recipe(rt, request)
        return dict(**row, approval=plan["approval"], hardware=plan["hardware"], notes=plan["notes"])

    @app.post("/api/h3/tests/run")
    async def run(request: dict):
        nonlocal active
        if not lock.acquire(False):
            raise HTTPException(409, "Test submission in progress")
        try:
            if await run_in_threadpool(queue_busy):
                raise HTTPException(409, "Wait for the Cockpit queue to finish")
            settings, row, plan = await run_in_threadpool(recipe, rt, request)
            if request.get("approval") != plan["approval"]:
                raise HTTPException(409, "Review the updated test before running")
            active = TestMonitor(rt, row, plan)
            return await rt.start_job(settings, monitor=active)
        finally:
            lock.release()

    @app.post("/api/h3/tests/auto")
    async def auto(request: dict):
        nonlocal active
        if not lock.acquire(False):
            raise HTTPException(409, "Test submission in progress")
        try:
            if await run_in_threadpool(queue_busy):
                raise HTTPException(409, "Wait for the Cockpit queue to finish")
            settings, row, plan = await run_in_threadpool(auto_recipe, rt, request)
            active = TestMonitor(rt, row, plan)
            return await rt.start_job(settings, monitor=active)
        finally:
            lock.release()
