"""ComfyUI compatibility corpus and lossless round-trip regression suite (WF-002, WF-003, TEST-001)."""
import json
import os
import sys
from pathlib import Path

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
for _p in (PLUGINS_ROOT, REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from wan2gp_studio.graph.comfy import DEFAULT_COMFY_REGISTRY, export_comfyui_ui, import_payload  # noqa: E402
from wan2gp_studio.graph.ir import SCHEMA, validate_graph  # noqa: E402

FIXTURES_DIR = Path(TESTS_DIR) / "fixtures" / "comfyui"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_corpus_t2i_checkpoint_ksampler_maps_cleanly():
    graph, report = import_payload(_load_fixture("t2i_checkpoint_ksampler_ui.json"))
    assert report["format"] == "comfyui-ui"
    assert report["partial"] is False
    assert report["unsupported_nodes"] == []
    assert validate_graph(graph)["ok"] is True

    by_type = {n["type"]: n for n in graph["nodes"]}
    assert "text" in by_type and "resolution_config" in by_type and "generate_image" in by_type
    gen = by_type["generate_image"]
    assert gen["params"]["model_type"] == "flux2_klein_4b"
    assert gen["params"]["num_inference_steps"] == 8
    assert gen["params"]["guidance_scale"] == 1.0
    assert gen["params"]["seed"] == 12345
    assert gen["params"]["negative_prompt"] == "blurry, watermark, low quality"
    assert by_type["text"]["params"]["text"] == "A red fox sitting in fresh snow, cinematic photo"
    assert by_type["resolution_config"]["params"]["resolution"] == "1024x768"
    assert len(graph["edges"]) >= 2


def test_corpus_wan_i2v_vhs_reroute_and_rgthree_lora():
    graph, report = import_payload(_load_fixture("wan_i2v_vhs_reroute_ui.json"))
    assert report["format"] == "comfyui-ui"
    assert report["partial"] is False
    assert validate_graph(graph)["ok"] is True

    by_type = {n["type"]: n for n in graph["nodes"]}
    assert {"input_video", "text", "lora_stack", "edit_video"} <= set(by_type.keys())
    gen = by_type["edit_video"]
    assert gen["params"]["model_type"] == "wan2_1_14B_i2v_480p"
    assert gen["params"]["num_inference_steps"] == 16
    assert gen["params"]["guidance_scale"] == 5.5
    assert gen["params"]["seed"] == 777
    assert gen["params"]["force_fps"] == "24"

    lora_node = by_type["lora_stack"]
    assert lora_node["params"]["activated_loras"] == ["wan_motion_style.safetensors"]
    assert lora_node["params"]["loras_multipliers"] == "0.75"

    # Reroute node was transparently bypassed; Note was preserved without making import partial.
    assert all(n["type"] != "Reroute" for n in graph["nodes"])
    notes = (graph.get("ui") or {}).get("comfy_notes") or []
    assert len(notes) == 1 and notes[0]["type"] == "Note"


def test_corpus_vhs_upscale_and_rife_postprocess():
    graph, report = import_payload(_load_fixture("vhs_upscale_rife_ui.json"))
    assert report["partial"] is False
    assert validate_graph(graph)["ok"] is True

    types = [n["type"] for n in graph["nodes"]]
    assert types.count("postprocess") == 2
    assert "input_video" in types
    pp_nodes = [n for n in graph["nodes"] if n["type"] == "postprocess"]
    ptypes = {n["params"]["process_type"] for n in pp_nodes}
    assert ptypes == {"spatial_upsampling", "temporal_upsampling"}
    assert len(graph["edges"]) == 2


def test_corpus_mixed_custom_nodes_lossless_preservation_and_roundtrip():
    source = _load_fixture("mixed_custom_nodes_lossless_ui.json")
    graph, report = import_payload(source)

    assert report["format"] == "comfyui-ui"
    assert report["partial"] is True
    assert report["lossless_preserved"] is True
    assert report["preserved_unsupported_count"] == 2
    assert report["preserved_edge_count"] >= 2
    assert validate_graph(graph)["ok"] is True

    # Supported nodes mapped to executable Studio IR.
    by_type = {n["type"]: n for n in graph["nodes"]}
    assert {"input_image", "text", "generate_image"} <= set(by_type.keys())
    gen = by_type["generate_image"]
    assert gen["params"]["model_type"] == "qwen_image_21_turbo_7B"
    assert gen["params"]["num_inference_steps"] == 8

    # Unsupported custom nodes preserved verbatim with widgets, inputs, outputs and reason.
    unsupported = graph.get("unsupported") or {}
    u_by_cls = {u["class_type"]: u for u in unsupported.get("nodes") or []}
    assert {"FaceDetailer", "ControlNetApplyAdvanced"} == set(u_by_cls.keys())
    assert u_by_cls["FaceDetailer"]["widgets_values"] == [512, True, 1024, 42, 12, 4.5]
    assert u_by_cls["ControlNetApplyAdvanced"]["widgets_values"] == [0.85, 0.0, 1.0]

    # Export back to ComfyUI UI JSON: supported + unsupported nodes + preserved links all survive!
    exported = export_comfyui_ui(graph)
    exp_types = {n["type"] for n in exported["nodes"]}
    assert {"input_image", "text", "generate_image", "FaceDetailer", "ControlNetApplyAdvanced"} <= exp_types
    # 3 executable edges (text->prompt, input_image->image_start, input_image->FaceDetailer)
    # + 2 unsupported-to-unsupported links (KSampler->FaceDetailer, FaceDetailer->ControlNetApplyAdvanced) = 5 links!
    assert len(exported["links"]) == 5

    # Re-importing the exported ComfyUI UI JSON stays lossless and valid.
    reimported, rereport = import_payload(exported)
    assert rereport["partial"] is True
    assert rereport["preserved_unsupported_count"] == 2
    assert validate_graph(reimported)["ok"] is True
    assert {u["class_type"] for u in reimported["unsupported"]["nodes"]} == {"FaceDetailer", "ControlNetApplyAdvanced"}


def test_corpus_comfy_api_wan_mixed_and_lossless_preservation():
    source = _load_fixture("comfy_api_wan_mixed.json")
    graph, report = import_payload(source)
    assert report["format"] == "comfyui-api"
    assert report["partial"] is True
    assert report["lossless_preserved"] is True
    assert report["preserved_unsupported_count"] == 1
    assert validate_graph(graph)["ok"] is True

    by_type = {n["type"]: n for n in graph["nodes"]}
    assert {"text", "generate_video"} <= set(by_type.keys())
    gen = by_type["generate_video"]
    assert gen["params"]["model_type"] == "ltx2_25_22B_distilled"
    assert gen["params"]["num_inference_steps"] == 12
    assert gen["params"]["guidance_scale"] == 3.5
    assert gen["params"]["seed"] == 2026
    assert gen["params"]["force_fps"] == "24"

    u_nodes = graph["unsupported"]["nodes"]
    assert len(u_nodes) == 1 and u_nodes[0]["class_type"] == "ControlNetApplyAdvanced"
    assert u_nodes[0]["raw_inputs"]["strength"] == 0.75
    assert len(graph["unsupported"]["edges"]) == 1


def test_corpus_comfyui_default_zimage_auraflow_ui():
    """Real ComfyUI v0.3.73 default_workflow.json pattern: UNETLoader -> ModelSamplingAuraFlow(shift=3) -> KSampler."""
    graph, report = import_payload(_load_fixture("comfyui_default_zimage_auraflow_ui.json"))
    assert report["format"] == "comfyui-ui"
    assert report["partial"] is False
    assert report["unsupported_nodes"] == []
    assert validate_graph(graph)["ok"] is True

    by_type = {n["type"]: n for n in graph["nodes"]}
    assert {"text", "resolution_config", "generate_image"} == set(by_type.keys())
    gen = by_type["generate_image"]
    assert gen["params"]["model_type"] == "z_image"
    assert gen["params"]["flow_shift"] == 3.0
    assert gen["params"]["num_inference_steps"] == 8
    assert gen["params"]["guidance_scale"] == 1.0
    assert gen["params"]["seed"] == 42
    assert gen["params"]["negative_prompt"] == "low quality, bad anatomy, extra digits"
    assert by_type["resolution_config"]["params"]["resolution"] == "1024x1024"
    assert "anime RPG game style" in by_type["text"]["params"]["text"]
    assert len(graph["edges"]) == 2


def test_corpus_comfyui_wan_i2v_createvideo_ui():
    """Modern ComfyUI v0.3+ Wan I2V chain: UNETLoader -> ModelSamplingSD3 -> KSampler + WanImageToVideo -> CreateVideo -> SaveVideo."""
    graph, report = import_payload(_load_fixture("comfyui_wan_i2v_createvideo_ui.json"))
    assert report["format"] == "comfyui-ui"
    assert report["partial"] is False
    assert validate_graph(graph)["ok"] is True

    by_type = {n["type"]: n for n in graph["nodes"]}
    assert {"input_image", "text", "resolution_config", "generate_video"} == set(by_type.keys())
    gen = by_type["generate_video"]
    assert gen["params"]["model_type"] == "wan2_1_14B_i2v_480p"
    assert gen["params"]["flow_shift"] == 5.0
    assert gen["params"]["video_length"] == 49
    assert gen["params"]["force_fps"] == "16"
    assert gen["params"]["num_inference_steps"] == 20
    assert gen["params"]["seed"] == 9001
    assert by_type["resolution_config"]["params"]["resolution"] == "832x480"

    # LoadImage -> WanImageToVideo(start_image) -> KSampler wired cleanly into generate_video.image_start!
    edge_pairs = {(e["source"]["node"], e["source"]["port"], e["target"]["node"], e["target"]["port"]) for e in graph["edges"]}
    img_node = by_type["input_image"]
    res_node = by_type["resolution_config"]
    txt_node = by_type["text"]
    assert (img_node["id"], "image", gen["id"], "image_start") in edge_pairs
    assert (res_node["id"], "settings", gen["id"], "resolution_config") in edge_pairs
    assert (txt_node["id"], "text", gen["id"], "prompt") in edge_pairs


def test_comfy_mapping_registry_exposes_expected_core_classes():
    supported = set(DEFAULT_COMFY_REGISTRY.list_supported_classes())
    for expected in (
        "CheckpointLoaderSimple",
        "UNETLoader",
        "ModelSamplingAuraFlow",
        "ModelSamplingSD3",
        "CLIPTextEncode",
        "EmptySD3LatentImage",
        "EmptyFlux2LatentImage",
        "EmptyLTXVLatentVideo",
        "EmptyMiniMaxH3LatentAV",
        "EmptyAceStep15LatentAudio",
        "WanImageToVideo",
        "WanFirstLastFrameToVideo",
        "WanVaceToVideo",
        "LTXVImgToVideo",
        "MiniMaxH3ImageToVideo",
        "CreateVideo",
        "SaveVideo",
        "SaveWEBM",
        "KSampler",
        "LoadImage",
        "VHS_LoadVideo",
        "VHS_VideoCombine",
        "WanVideoModelLoader",
        "WanVideoSampler",
        "Power Lora Loader (rgthree)",
        "ImageUpscaleWithModel",
        "RemoveBackground",
        "RIFE VFI",
        "Reroute",
    ):
        assert expected in supported
