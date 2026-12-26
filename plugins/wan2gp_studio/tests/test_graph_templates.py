"""Starter and pipeline templates: model binding, port-driven pruning and the HTTP endpoint."""
import copy

import pytest

from wan2gp_studio.graph.ir import validate_graph
from wan2gp_studio.graph.templates import build_templates

MI = {"image": {"start": True, "end": False, "reference": False, "control": False}, "video": {"control": False, "continue": False}, "audio": {}}
NOIMG = {"image": {"start": False, "end": False, "reference": False, "control": False}, "video": {"control": False, "continue": False}, "audio": {}}


def _def(mt, media_inputs):
    return {"model_type": mt, "image_outputs": "image" in str(media_inputs), "metadata": {"media_inputs": copy.deepcopy(media_inputs)}}


def _model(mt, output, family, available=True):
    return {"model_type": mt, "name": mt, "family": family, "main_output": [output], "availability": {"available": available}}


FLUX = _model("flux_dev", "image", "flux")
QWEN_EDIT = _model("qwen_image_edit", "image", "qwen_image_edit")
LTX = _model("ltx2_a", "video", "ltx")
VACE = _model("wan_vace", "video", "wan")
MODELS = [FLUX, QWEN_EDIT, _model("fibo2_rmbg3", "image", "utility"), LTX, VACE, _model("ace_step", "audio", "ace_step")]
DEFS = {
    "flux_dev": _def("flux_dev", NOIMG),
    "qwen_image_edit": _def("qwen_image_edit", MI),
    "wan_vace": _def("wan_vace", {**MI, "video": {"control": True, "continue": False}}),
    "ace_step": _def("ace_step", NOIMG),
}
SPATIAL_VIDEO = {"type": "spatial_upsampling", "id": "seedvr2", "status": "enabled", "media": ["video"], "weights": {"status": "installed"}}
SPATIAL_VIDEO_NO_WEIGHTS = {"type": "spatial_upsampling", "id": "ltx_refine", "status": "enabled", "media": ["video"], "weights": {"status": "missing"}}
TEMPORAL = {"type": "temporal_upsampling", "id": "rife", "status": "enabled", "media": ["video"], "weights": {"status": "not_required"}}


def _build(models=MODELS, defs=DEFS, processes=()):
    return {t["id"]: t for t in build_templates(models, defs, list(processes))}


def test_every_template_is_valid_ir_and_covers_the_core_pipelines():
    templates = _build()
    assert len(templates) == 12
    for template in templates.values():
        assert validate_graph(template["graph"])["ok"], f"{template['id']}: {validate_graph(template['graph'])['errors']}"
    categories = {template["id"]: template["category"] for template in templates.values()}
    assert sum(1 for c in categories.values() if c == "basics") == 6
    assert categories["pipe-t2i-upscale"] == categories["pipe-audio-music"] == "pipelines"
    assert templates["pipe-t2i-upscale"]["category_label"] == "Pipelines"
    assert templates["pipe-i2v-upscale"]["steps"] == ["Start Image", "Prompt", "Generate Video", "Spatial Upscale", "Temporal Upscale"]


def test_models_are_bound_to_the_installed_family_of_each_role():
    templates = _build(processes=[SPATIAL_VIDEO, TEMPORAL])
    assert templates["pipe-t2i-upscale"]["models"] == {"gen1": "flux_dev"}  # an edit model is never the text-to-image pick
    assert templates["pipe-image-edit"]["models"] == {"gen1": "qwen_image_edit"}
    assert templates["pipe-bg-removal"]["models"] == {"gen1": "fibo2_rmbg3"}
    assert templates["pipe-video-control"]["models"] == {"gen1": "wan_vace"}
    assert templates["pipe-audio-music"]["models"] == {"gen1": "ace_step"}
    assert templates["pipe-i2v-upscale"]["ready"] is True
    upscales = [n["params"]["method"] for n in templates["pipe-i2v-upscale"]["graph"]["nodes"] if n["type"] == "postprocess"]
    assert upscales == ["seedvr2", "rife"]


def test_an_unavailable_model_yields_to_an_available_one_and_to_nothing_else():
    flux, edit = dict(FLUX, availability={"available": False, "status": "downloadable"}), dict(QWEN_EDIT)
    ltx = dict(LTX, availability={"available": False})
    templates = _build(models=[flux, edit, ltx], defs=DEFS)
    assert templates["pipe-t2i-upscale"]["models"] == {"gen1": "flux_dev"}  # the preferred family, unavailable or not
    assert templates["pipe-i2v-upscale"]["models"] == {"gen1": "ltx2_a"}  # unavailable beats absent


def test_missing_models_keep_the_shape_and_report_what_is_missing():
    templates = _build(models=[FLUX], defs=DEFS)
    video = templates["pipe-video-control"]
    assert video["ready"] is False
    assert video["missing"] == ["No installed video control model (VACE / Wan Control)"]
    assert video["graph"]["nodes"][2]["params"]["model_type"] == "wan2_1_14B_i2v_480p"  # the documented default


def test_inputs_the_model_has_no_port_for_are_left_out():
    ltx = _model("ltx2_t2v", "video", "ltx")
    templates = _build(models=[ltx], defs={"ltx2_t2v": _def("ltx2_t2v", NOIMG)}, processes=[SPATIAL_VIDEO, TEMPORAL])
    template = templates["pipe-i2v-upscale"]
    nodes = {n["id"]: n for n in template["graph"]["nodes"]}
    assert "img1" not in nodes and "prompt1" in nodes  # the orphaned start image goes, the prompt stays
    assert all(e["source"]["node"] != "img1" for e in template["graph"]["edges"])
    assert template["notes"] == ["'Generate Video' has no 'image_start' input on model ltx2_t2v; that input is left out"]
    assert validate_graph(template["graph"])["ok"]


def test_a_stage_without_an_enabled_weighted_processor_is_not_ready():
    templates = _build(processes=[SPATIAL_VIDEO_NO_WEIGHTS, TEMPORAL])
    template = templates["pipe-i2v-upscale"]
    assert template["ready"] is False
    assert template["missing"] == ["No enabled spatial upsampling processor for video with installed weights"]
    assert template["notes"] == []


def test_without_a_processor_catalog_the_usual_methods_are_used():
    template = _build()["pipe-i2v-upscale"]
    methods = [n["params"]["method"] for n in template["graph"]["nodes"] if n["type"] == "postprocess"]
    assert methods == ["lanczos", "rife"]
    assert any("no temporal upsampling processors" in note for note in template["notes"])


def test_headless_templates_are_structurally_valid_and_never_claim_to_be_ready():
    for template in build_templates():
        assert validate_graph(template["graph"])["ok"]
        if any(n["type"].startswith(("generate", "edit")) for n in template["graph"]["nodes"]):
            assert template["ready"] is False and template["missing"]
        else:
            assert template["ready"] is True  # the ffmpeg chain needs no model


def test_the_endpoint_serves_templates_adapted_to_the_session_models(tmp_path, monkeypatch):
    import os
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from wan2gp_studio.plugin import WanGPStudioPlugin

    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins-root"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {"image_save_path": str(tmp_path / "images"), "workspaces_dir": str(tmp_path / "workspaces")}
    os.makedirs(tmp_path / "images", exist_ok=True)
    plugin._get_session = lambda: SimpleNamespace(
        list_model_defs=lambda **k: [DEFS["flux_dev"], DEFS["qwen_image_edit"]],
        list_model_metadata=lambda **k: [FLUX, QWEN_EDIT],
        get_default_settings=lambda mt: {},
    )
    plugin.app = SimpleNamespace(plugin_manager=SimpleNamespace(get_all_plugins=lambda: {}))
    with TestClient(plugin.create_web_app()) as client:
        response = client.get("/api/graph/templates")
    assert response.status_code == 200
    templates = {t["id"]: t for t in response.json()}
    assert templates["pipe-t2i-upscale"]["models"] == {"gen1": "flux_dev"}
    assert templates["pipe-audio-music"]["ready"] is False
    assert {"id", "name", "description", "category", "category_label", "graph", "ready", "missing", "notes", "models", "steps"} <= set(templates["i2v-basic"])


@pytest.mark.parametrize("role_id", ["t2i", "edit_image", "bg_removal", "i2v", "video_control", "audio"])
def test_every_role_has_a_unique_default_and_label(role_id):
    from wan2gp_studio.graph.templates.adapt import _ROLE_BY_ID

    role = _ROLE_BY_ID[role_id]
    assert role.default and role.label().endswith(")")
