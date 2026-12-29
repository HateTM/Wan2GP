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
