"""Opt-in H3 planning for the current host model. No model loads or downloads."""
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from statistics import median

from fastapi import HTTPException
from shared.utils import generation_overrides as overrides
from shared import config_groups

from .h3_checkpoint import inspect_file, require
from .h3_metrics import hardware, database

# SHA-256 of exact header bytes, not of weights. Do not infer distillation from filenames.
REGISTRY = {
    "2f38b3a076ca6df3ddc4b6594a15c3c741df43be88bc35b67dffa53c35ff5863": ("FastH3 Omni QAD", "fast"),
    "bac2dd0d8fcb9871647f04554a861689e686a818819e06f912e317428876ef8f": ("Singularity v2 INT8", "unknown"),
    "6a43b0cf7351ab8d246dcb113eac64aa09663886f83de013c196da005ccbe39b": ("WAS Singularity v2", "unknown"),
    "8b8997bdba49d776050d2e08bdc59b9c3e394df623af0cd00f4ec5e5f5edeac5": ("DaSiWa GXS3 v6", "base"),
    "7a16c592a0fc12e7420013b607cf9ae375db6854846e02d5ac55ceddd95b8bba": ("DaSiWa GXS3 v6", "base"),
    "7c24fed8aaaddeeb3a6aaca7fa5e118bb9798c844381a49f083b1446807b50a5": ("DaSiWa GXS3 v6 Turbo", "turbo"),
    "0cd63632bae8b22adc814fa5b026015ed359e2742f2512223e19fe7f3dffb310": ("DaSiWa GXS3 v6 Turbo", "turbo"),
}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def resolve(host, model, settings, options):
    model_id = settings["model_type"]
    require(model.get("architecture") == "minimax_h3_ref2va_pruned", "Select pruned H3 Ref2VA")
    model = model.copy()
    groups = host.get_model_config_groups(model_id, model)
    selected = {}
    for index, value, entry in config_groups.selected_model_configs(groups, settings.get("config")):
        selected[groups[index-1].get("_id", str(index))] = value
        model.update(entry)
    require(not any(model.get(k) for k in ("vdn", "ptd", "veda", "hyperflow", "dwd", "URLs2"))
            and (not model.get("pdd") or model.get("fasth3")), "Specialized schedule needs its native preset")
    quant, encoder = host.compute_quantization(options)
    filename = host.get_model_filename(model_id, quant, host.transformer_dtype_policy, model_def=model)
    require(isinstance(filename, str) and filename.endswith(".safetensors"), "Single Safetensors checkpoint required")
    location = host.fl.get_local_model_filename(filename)
    require(location, "Checkpoint not installed. Select a local H3 model to inspect its header.")
    checkpoint = inspect_file(Path(location))
    require(checkpoint["fast"] == bool(model.get("fasth3")), "FastH3 metadata and host model disagree")
    handler = host.get_model_handler(model_id)
    resolved = handler.resolve_runtime_model_def(model, {"transformer_quantization": quant})
    urls = host.get_model_recursive_prop(model_id, "text_encoder_URLs", return_list=True, model_def=resolved)
    require(urls, "Missing H3 text encoder definition")
    text = host.get_model_filename(model_id, encoder, host.transformer_dtype_policy, URLs=urls)
    video = resolved.get("video_vae_file")
    audio = resolved.get("audio_vae_file", "MiniMax-H3-audio_vae_fp32.safetensors")
    require(text and video and audio, "Missing H3 codec or encoder definition")
    missing = []
    if not host.fl.get_local_model_filename(text, extra_paths=resolved.get("text_encoder_folder")):
        missing.append("text encoder")
    for label, item in (("video VAE", video), ("audio VAE", audio)):
        if not host.fl.locate_file(item, error_if_none=False):
            missing.append(label)
    require(not missing, "Missing local components: " + ", ".join(missing))
    selected.setdefault("video_vae", Path(video).name)
    selected.setdefault("text_encoder", Path(text).name)
    return checkpoint, selected, (quant, encoder, text, video, audio)


def schedule(checkpoint, settings):
    name, mode = REGISTRY.get(checkpoint["header_id"], ("Unregistered H3", "unknown"))
    require(name != "Unregistered H3", "Header not in the audited H3 registry")
    loras = settings.get("activated_loras") or []
    require(isinstance(loras, list), "Check the LoRA selection")
    patch = {}
    if loras:
        require(mode == "base", "External LoRA disabled for distilled or unverified checkpoints")
        require(len(loras) == 1, "Only one verified adapter profile can be checked")
        folder = Path(__file__).resolve().parents[2] / "profiles" / "minimax_h3_ref2va"
        for path in sorted(folder.glob("Lightx2v Ref2V *.json")):
            preset = json.loads(path.read_text(encoding="utf-8"))
            if [Path(str(x)).name for x in preset["activated_loras"]] == [Path(str(loras[0])).name]:
                require(str(settings.get("loras_multipliers")) == str(preset["loras_multipliers"]),
                        "Use the adapter profile's original multiplier")
                patch = {key: preset[key] for key in ("num_inference_steps", "sample_solver", "flow_shift", "guidance_scale")}
                mode = path.stem
                break
        else:
            raise ValueError("No matching Ref2VA adapter profile")
    elif mode == "fast":
        patch = dict(num_inference_steps=8, sample_solver="euler", flow_shift=12, guidance_scale=1, guidance_phases=1)
    elif mode in ("base", "turbo"):
        turbo = mode == "turbo"
        steps = settings.get("num_inference_steps")
        shift = settings.get("flow_shift")
        patch = dict(num_inference_steps=steps if steps in ((4, 8) if turbo else range(20, 26)) else (8 if turbo else 25),
                     sample_solver="euler", flow_shift=shift if (6 if turbo else 10) <= float(shift or 0) <= 12 else 12)
    return name, mode, patch


def choose_profile(hw, settings, history):
    # Conservative screening only. Never count the checkpoint file as resident RAM.
    free = hw["vram_total"] - hw["vram_used"]
    ram = hw["ram_free"]
    resolution = re.fullmatch(r"(\d{1,5})[xX×](\d{1,5})", str(settings.get("resolution", "")))
    frames = float(settings.get("video_length") or 0)
    require(0 <= frames <= 1000000, "Invalid H3 frame count")
    pixels = int(resolution[1]) * int(resolution[2]) if resolution else 0
    units = pixels * frames / (960 * 544 * 124) if frames and pixels else None
    reserve = 2048 + int(1536 * units) if units else 6144
    require(ram >= 2048 and free >= 2048, "Less than 2 GiB available RAM or VRAM. Free memory and refresh.")
    if ram < 6144 or free < reserve:
        candidates = [5]
    elif free < reserve + 2048:
        candidates = [4.5, 5]
    elif ram < 10240 or units is None:
        candidates = [4, 4.5, 5]
    else:
        candidates = [0, 4, 4.5, 5]
    scores = {}
    for profile in candidates:
        rows = [r for r in history if r["profile"] == profile]
        if rows and rows[0]["oom"] and time.time() - rows[0].get("stamp", time.time()) < 3600:
            continue
        times = [r["seconds"] for r in rows if r["status"] == "completed" and r["samples"] >= 2
                 and r["seconds"] and r["swap_growth"] < 512 and r["vram_peak"] < hw["vram_total"] - 512]
        scores[profile] = median(times) if len(times) >= 3 else None
    require(scores, "Recent OOM on all feasible profiles. Free memory before retrying.")
    timed = [key for key, value in scores.items() if value is not None]
    profile = min(timed, key=scores.get) if len(timed) >= 2 else next(iter(scores))
    return profile, reserve, "median" if len(timed) >= 2 else "heuristic"


def plan(rt, settings, host):
    options = overrides.parse_overrides(settings.get("overrides") or "")
    model = rt.session_or_503().get_model_def(settings["model_type"])
    require(model and host, "Active WanGP model required")
    checkpoint, selected, precision = resolve(host, model, settings, options)
    name, mode, patch = schedule(checkpoint, settings)
    hw = hardware(rt.telemetry)
    require(hw["vram_total"], "GPU telemetry unavailable")
    supported = set(host.override_attention_modes_supported) & set(host.override_attention_modes_installed)
    attention = options.get("attention_mode") or "sdpa"
    if mode == "fast":
        require(hw.get("sm", 0) >= 80, "FastH3 VSA requires SM80+")
        attention = "vsa"
    else:
        require(attention in supported, "Unsupported attention override")
    options["attention_mode"] = attention
    options.pop("memory_profile", None)
    effective = {**settings, **patch, "overrides": overrides.format_overrides(options)}
    fields = ("model_type", "config", "resolution", "video_length", "num_inference_steps", "sample_solver",
              "flow_shift", "guidance_scale", "guidance_phases", "image_prompt_type", "video_prompt_type",
              "activated_loras", "loras_multipliers", "overrides", "force_fps", "batch_size")
    chunker = getattr(getattr(host, "attention_kit", None), "chunker", "unknown")
    if str(effective.get("video_length")).strip().lower().endswith("s"):
        host.apply_video_length_duration(effective, model)
    workload = digest([checkpoint["header_id"], precision, chunker, {k: effective.get(k) for k in fields},
                       {k: hw.get(k) for k in ("gpu", "sm", "torch", "wgpkernels", "sagegp", "vram_total", "ram_total")}])
    rows = database(rt.history.state_dir(), workload)
    profile, reserve, basis = choose_profile(hw, effective, rows)
    patch["overrides"] = overrides.format_overrides(dict(options, memory_profile=profile))
    patch = {k: v for k, v in patch.items() if settings.get(k) != v}
    notes = ["Header checked only. Runtime and peak memory are unverified."]
    notes.append(f"Host chunker: {chunker}.")
    if profile in (4.5, 5) and chunker != "extreme":
        notes.append("Consider Extreme Chunker in host settings. No global setting will be changed.")
    if mode == "unknown":
        notes.append("Distillation unverified. Existing sampling settings retained.")
    if settings.get("activated_loras"):
        notes.append("Adapter matched by preset name only. Check the adapter revision before submitting.")
    if "sageadaptative" in supported and mode != "fast":
        notes.append("SageGP Adaptive is available as an explicit attention override.")
    if checkpoint["quant"] == "NVFP4" and (hw.get("sm", 0) < 120 or not hw["wgpkernels"]):
        notes.append("Native Blackwell NVFP4 acceleration not confirmed.")
    return dict(model=name, mode=mode, checkpoint=checkpoint, hardware=hw, profile=profile,
                attention=attention, reserve=reserve, basis=basis, patch=patch, history=rows[:5],
                encoder=selected.get("text_encoder") or precision[1] or "auto",
                vae=selected.get("video_vae", "auto"), workload=workload, notes=notes,
                approval=digest([workload, patch, profile]))


def preview(rt, settings):
    try:
        return plan(rt, settings, sys.modules.get("wgp") or sys.modules.get("__main__"))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (OSError, KeyError, TypeError, AttributeError, ArithmeticError, RecursionError, RuntimeError) as exc:
        raise HTTPException(422, "Unable to validate H3 settings or checkpoint") from exc
