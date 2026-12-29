from plugins.wan2gp_studio.pose_targets import (
    patch_video_prompt_type,
    pose_control_note_for_model,
    pose_targets_for_model,
)


def test_start_frame_target_from_image_prompt_allowed():
    model_def = {"image_prompt_types_allowed": "SE"}
    targets = pose_targets_for_model(model_def)
    modes = [t["applyMode"] for t in targets]
    assert "image_start" in modes
    assert "image_refs" not in modes
    assert "image_guide" not in modes
    start = next(t for t in targets if t["target_key"] == "image_start")
    assert start["map_kinds"][0] == "shaded"
    assert start["video_prompt_type_patch"] == ""


def test_reference_images_target_uses_image_ref_choice():
    model_def = {
        "image_ref_choices": {"choices": [("None", ""), ("References", "I"), ("Background", "K")]},
    }
    targets = pose_targets_for_model(model_def)
    refs = next(t for t in targets if t["applyMode"] == "image_refs")
    assert refs["target_key"] == "image_refs"
    assert refs["video_prompt_type_add"] == "I"
    assert "shaded" in refs["map_kinds"]
    assert pose_control_note_for_model(model_def, targets) != ""


def test_qwen21_raw_control_image_target_has_no_reextraction():
    model_def = {
        "image_outputs": True,
        "image_prompt_types_allowed": "",
        "inpaint_support": True,
        "guide_preprocessing": {
            "selection": ["", "PV", "DV", "SV", "CV", "V"],
            "labels": {"V": "Control Image"},
        },
        "image_ref_choices": {"choices": [("None", ""), ("People", "KI")]},
    }
    targets = pose_targets_for_model(model_def)
    guide = next(t for t in targets if t["applyMode"] == "image_guide")
    assert guide["target_key"] == "image_guide"
    assert guide["video_prompt_type_patch"] == "V"
    assert guide["replace_process_letters"] == "CDELMOPSU"
    assert pose_control_note_for_model(model_def, targets) == ""
    assert patch_video_prompt_type("PVK", "V") == "VK"


def test_skip_video_guide_preprocess_models_never_get_control_target():
    # minimax_h3 excerpts / ltx2 / magi2 / recon3d / nemotron_transcribe style models
    for model_def in (
        {"skip_video_guide_preprocess": True, "guide_preprocessing": {"selection": ["", "PV", "V"]}},
        {"skip_video_guide_preprocess": "1", "guide_preprocessing": {"selection": ["V"]}},
        {"custom_preprocessor": "Extracting Pose Information", "guide_preprocessing": {"selection": ["V"]}},
        {"guide_preprocessing": {"selection": ["", "PV", "DV"]}},  # only re-extracting modes
    ):
        targets = pose_targets_for_model(model_def)
        assert all(t["applyMode"] != "image_guide" for t in targets)
        note = pose_control_note_for_model(model_def, targets)
        assert note and "Control via guide preprocessing is unavailable" in note


def test_pose_targets_exposed_on_model_detail_endpoint(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from plugins.wan2gp_studio.plugin import WanGPStudioPlugin

    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins-root"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {"save_path": str(tmp_path / "out"), "workspaces_dir": str(tmp_path / "workspaces")}

    class FakeSession:
        def get_model_def(self, model_type):
            return {"name": model_type, "guide_preprocessing": {"selection": ["V"]}}

        def get_model_settings(self, *a, **k):
            return {"settings": []}

        def list_loras(self, *a, **k):
            return {}

        def list_model_metadata(self, **k):
            return [{"model_type": "m1", "media_inputs": {"image": {"start": True}}}]

        def get_model_selection_metadata(self, mt):
            return {}

        def get_default_settings(self, mt):
            return {"resolution": "1024x1024"}

        def get_model_schema(self, mt):
            return {"metadata": {}}

    plugin._get_session = lambda: FakeSession()
    app = plugin.create_web_app()
    client = TestClient(app)
    response = client.get("/api/models/m1")
    assert response.status_code == 200, response.text
    body = response.json()
    assert "pose_targets" in body
    assert {t["applyMode"] for t in body["pose_targets"]} == {"image_start", "image_guide"}
