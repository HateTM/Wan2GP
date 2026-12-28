import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins"))
sys.path.insert(0, str(ROOT))
from wan2gp_studio import h3_optimizer as opt, h3_metrics as metrics
from wan2gp_studio.h3_checkpoint import inspect_file, inspect_header
from wan2gp_studio.plugin import WanGPStudioPlugin


def header(bits):
    tensors = {}
    offset = 0

    def add(name, dtype, shape, width=1):
        nonlocal offset
        import math
        end = offset + math.prod(shape) * width
        tensors["model.diffusion_model." + name] = dict(dtype=dtype, shape=shape, data_offsets=[offset, end])
        offset = end

    add("adaln_t_table", "F32", [1025, 8], 4)
    add("audio_patch_proj.weight", "BF16", [1], 2)
    add("token_refiner.test", "BF16", [1], 2)
    for i in range(50):
        base = f"blocks.{i}.attn.out_proj."
        add(base + "weight", "I8", [5376, 7168 * bits // 8])
        add(base + "weight_s_rel", "F8_E4M3", [5376, 448 if bits == 4 else 224])
        add(base + "weight_s_channel", "F32", [5376], 4)
        if bits == 4:
            add(base + "weight_codebook", "F32", [16], 4)
    raw = json.dumps(tensors).encode()
    return raw, offset + 8 + len(raw)


def test_packing_and_bounds(tmp_path):
    raw, n = header(4)
    assert inspect_header(raw, n)["packed_layers"] == 50
    with pytest.raises(ValueError, match="W6A8"):
        inspect_header(*header(6))
    with pytest.raises(ValueError, match="Truncated"):
        inspect_header(raw, n - 1)
    path = tmp_path / "model.safetensors"
    path.write_bytes((2**40).to_bytes(8, "little"))
    with pytest.raises(ValueError, match="length"):
        inspect_file(path)


def checkpoint(mode):
    key = next(k for k, v in opt.REGISTRY.items() if v[1] == mode)
    return dict(header_id=key, quant="NVFP4" if mode == "fast" else "W4A8", fast=mode == "fast")


@pytest.mark.parametrize("mode", ["fast", "turbo", "unknown"])
def test_no_stacked_turbo(mode):
    with pytest.raises(ValueError, match="LoRA"):
        opt.schedule(checkpoint(mode), {"activated_loras": ["turbo.safetensors"]})


def test_distilled_and_adapter():
    assert opt.schedule(checkpoint("turbo"), dict(num_inference_steps=4, flow_shift=6))[2]["flow_shift"] == 6
    assert opt.schedule(checkpoint("base"), {})[2]["num_inference_steps"] == 25
    profile = ROOT / "profiles/minimax_h3_ref2va/Lightx2v Ref2V 8 Steps v1.1 768p.json"
    settings = json.loads(profile.read_text())
    assert opt.schedule(checkpoint("base"), settings)[2]["num_inference_steps"] == 8
    settings["loras_multipliers"] = "0.5"
    with pytest.raises(ValueError, match="multiplier"):
        opt.schedule(checkpoint("base"), settings)


def hw():
    return dict(gpu="test", ram_free=15000, ram_total=32000, vram_total=12227, vram_used=200,
                sm=120, wgpkernels="1.8.1")


def test_memory_and_history():
    settings = dict(resolution="960x544", video_length=124)
    rows = [dict(profile=p, status="completed", samples=3, seconds=t, vram_peak=7000,
                 swap_growth=0, oom=False) for p, t in [(0, 20), (4, 10)] * 3]
    assert opt.choose_profile(hw(), settings, rows)[::2] == (4, "median")
    rows[1]["oom"] = True
    assert opt.choose_profile(hw(), settings, rows)[0] == 0
    assert opt.choose_profile(dict(hw(), ram_free=4000), settings, [])[0] == 5
    assert opt.choose_profile(dict(hw(), vram_used=8000), settings, [])[0] == 4.5
    with pytest.raises(ValueError):
        opt.choose_profile(dict(hw(), ram_free=500), settings, [])


def test_preview_and_queue(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins"))
    gpu = hw()
    monkeypatch.setattr(opt, "hardware", lambda _: gpu)
    monkeypatch.setattr(metrics, "memory", lambda _: dict(gpu, rss=500, swap=50))
    monkeypatch.setattr(opt, "inspect_file", lambda _: checkpoint("fast"))
    host = SimpleNamespace(get_model_config_groups=lambda *a: [{}] * len(opt.config_groups.CONFIG_KEYS),
                           fl=SimpleNamespace(locate_file=lambda *a, **k: "vae.safetensors",
                                              get_local_model_filename=lambda *a, **k: "model.safetensors"),
                           get_model_handler=lambda _: SimpleNamespace(resolve_runtime_model_def=lambda *a: dict(video_vae_file="test")),
                           get_model_recursive_prop=lambda *a, **k: ["encoder.safetensors"],
                           compute_quantization=lambda _: ("int8", "int8"), transformer_dtype_policy="",
                           get_model_filename=lambda *a, **k: "model.safetensors",
                           override_attention_modes_supported=["sdpa"], override_attention_modes_installed=["sdpa"])
    monkeypatch.setitem(sys.modules, "wgp", host)
    submitted = []

    def submit(settings, callbacks):
        submitted.append(settings)
        callbacks.on_progress(SimpleNamespace(progress=1))
        return SimpleNamespace(result=lambda: SimpleNamespace(success=True, generated_files=[], errors=[]))

    session = SimpleNamespace(get_model_def=lambda _: dict(architecture="minimax_h3_ref2va_pruned", fasth3=True),
                              submit_task=submit)
    plugin = WanGPStudioPlugin()
    plugin.server_config = {"workspaces_dir": str(tmp_path)}
    plugin._get_session = lambda: session
    settings = dict(model_type="test", resolution="960x544", video_length=124, prompt="private prompt",
                    overrides="compilation='cudagraph'")
    with TestClient(plugin.create_web_app()) as client:
        response = client.post("/api/h3/preview", json=settings)
        assert response.status_code == 200, response.text
        plan = response.json()
        assert plan["profile"] == 0 and plan["attention"] == "vsa"
        host.fl.locate_file = lambda *a, **k: None
        missing = client.post("/api/h3/preview", json=settings)
        assert missing.status_code == 422 and "audio VAE" in missing.text
        host.fl.locate_file = lambda *a, **k: "vae.safetensors"
        host.apply_video_length_duration = lambda data, _: data.update(video_length=124)
        seconds = client.post("/api/h3/preview", json=dict(settings, video_length="5s"))
        assert seconds.json()["reserve"] == plan["reserve"]
        assert "video_length" not in seconds.json()["patch"]
        payload = {"settings": dict(settings, _cockpit_h3=plan["approval"])}
        gpu["ram_free"] = 4000
        assert client.post("/api/jobs", json=payload).status_code == 409
        assert not submitted
        gpu["ram_free"] = 15000
        assert client.post("/api/jobs", json=payload).status_code == 200
        assert len(submitted) == 1
        task = submitted[0]
        assert "_cockpit_h3" not in task and task["num_inference_steps"] == 8
        assert "memory_profile=0" in task["overrides"] and "cudagraph" in task["overrides"]
        assert task["resolution"] == settings["resolution"] and task["video_length"] == 124
        for _ in range(100):
            rows = metrics.database(tmp_path / "studio", plan["workload"])
            if rows:
                break
            time.sleep(.02)
        assert rows[0]["status"] == "completed" and rows[0]["samples"] >= 1
        assert b"private prompt" not in (tmp_path / "studio/h3.sqlite3").read_bytes()
