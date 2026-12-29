import os
import sys
from types import SimpleNamespace

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
sys.path.insert(0, PLUGINS_ROOT)
sys.path.insert(0, REPO_ROOT)

from wan2gp_studio.graph.nodes import build_task_settings  # noqa: E402
from wan2gp_studio.submission import normalize_submission_settings  # noqa: E402


def test_separate_task_modes_collapse_to_full_prompt():
    for mode in ("PG", "G", "P", "0", "pg", " g "):
        result = normalize_submission_settings({"model_type": "m", "multi_prompts_gen_type": mode})
        assert result["multi_prompts_gen_type"] == "FG", mode


def test_sliding_window_and_full_prompt_modes_are_preserved():
    for mode in ("W", "PW", "FG", "1", "2"):
        settings = {"model_type": "m", "multi_prompts_gen_type": mode}
        assert normalize_submission_settings(settings) == settings


def test_missing_prompt_mode_is_left_untouched():
    settings = {"model_type": "m", "prompt": "a\n\nb"}
    assert normalize_submission_settings(settings) is settings


def test_workflow_task_settings_normalize_prompt_mode():
    host = SimpleNamespace(
        get_default_settings=lambda _mt: {"multi_prompts_gen_type": "PG", "num_inference_steps": 8},
        get_model_def=lambda mt: {"model_type": mt},
    )
    node = {"id": "gen", "type": "generate_video", "params": {"model_type": "t2v-test"}}
    settings = build_task_settings(node, {"prompt": ["first paragraph\n\nsecond paragraph"]}, None, host)
    assert settings["multi_prompts_gen_type"] == "FG"
    assert settings["prompt"] == "first paragraph\n\nsecond paragraph"


def test_engine_settings_preserve_history_and_vace_controls():
    from wan2gp_studio.submission import engine_settings

    controls = {"model_type": "vace_1.3B", "image_guide": "test.png",
                "video_prompt_type": "V", "control_net_weight": 0.85}
    saved = {**controls, "studio_pose_camera": {"version": 1}, "sceneMeta": {"version": 2}}
    assert engine_settings(saved) == controls
    assert saved["studio_pose_camera"]["version"] == 1
    assert saved["sceneMeta"]["version"] == 2


def test_vace_video_guide_lifetime(tmp_path):
    from contextlib import ExitStack
    from pathlib import Path
    from PIL import Image
    from wan2gp_studio.graph.media_ops import probe
    from wan2gp_studio.submission import prepare_engine_task

    source = tmp_path / "pose.png"
    Image.new("RGB", (96, 64), "blue").save(source)
    saved = {"model_type": "vace_1.3B", "image_mode": 0, "video_length": 17,
             "image_guide": str(source), "video_prompt_type": "V", "control_net_weight": 0.85,
             "studio_pose_camera": {"version": 1}}
    with ExitStack() as resources:
        task = prepare_engine_task(saved, resources)
        assert "image_guide" not in task and "studio_pose_camera" not in task
        assert task["control_net_weight"] == 0.85
        guide = Path(task["video_guide"])
        stream = probe(guide)["streams"][0]
        assert int(stream["nb_frames"]) == 17
        assert stream["width"] == 96 and stream["height"] == 64
        image_task = prepare_engine_task({**saved, "image_mode": 1}, resources)
        assert image_task["image_guide"] == str(source) and "video_guide" not in image_task
    assert source.is_file() and not guide.exists()
    assert saved["studio_pose_camera"] == {"version": 1}


def test_vace_guide_choice_uses_model_metadata(tmp_path):
    from contextlib import ExitStack
    from pathlib import Path
    from PIL import Image
    from wan2gp_studio.submission import needs_vace_video_guide, prepare_engine_task

    vace_def = {"architecture": "vace_1.3B", "guide_preprocessing": {"selection": ["V"]}}
    other_def = {"architecture": "wan2_2_14B", "image_outputs": False}
    task = {"model_type": "alias", "image_mode": 0, "image_guide": "pose.png", "video_prompt_type": "VP"}
    assert needs_vace_video_guide(task, vace_def) is True
    assert needs_vace_video_guide({**task, "image_mode": 1}, vace_def) is False
    assert needs_vace_video_guide({**task, "model_type": "vace_14B"}, other_def) is False
    assert needs_vace_video_guide({**task, "model_type": "vace_14B"}, None) is True

    source = tmp_path / "pose.png"
    Image.new("RGB", (64, 48), "red").save(source)
    saved = {"model_type": "alias", "image_mode": 0, "video_length": 5, "image_guide": str(source),
             "video_prompt_type": "VP", "studio_pose_camera": {"version": 1}}
    work = tmp_path / "studio" / "tmp" / "vace"
    with ExitStack() as resources:
        converted = prepare_engine_task(saved, resources, model_def=vace_def, work_dir=work)
        assert "image_guide" not in converted and converted["video_prompt_type"] == "V"
        assert Path(converted["video_guide"]).resolve().is_relative_to(work.resolve())
        unchanged = prepare_engine_task(saved, resources, model_def=other_def, work_dir=work)
        assert unchanged["image_guide"] == str(source) and "video_guide" not in unchanged
    assert list(work.iterdir()) == []


def test_vace_work_dir_cleanup(tmp_path):
    from wan2gp_studio.submission import cleanup_vace_work_dir, vace_work_dir
    work = vace_work_dir(tmp_path)
    orphan = work / "guide-old"
    orphan.mkdir(parents=True)
    (orphan / "guide.mp4").write_bytes(b"stale")
    cleanup_vace_work_dir(work)
    assert work.is_dir() and list(work.iterdir()) == []
