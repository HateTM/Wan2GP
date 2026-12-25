"""Verify native_settings and graph node ports work from real defaults/*.json + WanGP model handlers without wan2gp-wanflow-ui."""
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from plugins.wan2gp_studio.graph.native_settings import build_native_settings, build_resolution_choices  # noqa: E402
from plugins.wan2gp_studio.graph.ir import node_ports  # noqa: E402
from models.qwen21.qwen21_handler import family_handler as qwen21_handler  # noqa: E402


def test_native_settings_and_ports_without_wanflow():
    for name in ("qwen_image_21_7B.json", "qwen_image_21_turbo_7B.json"):
        raw = json.loads((REPO_ROOT / "defaults" / name).read_text(encoding="utf-8"))
        model = dict(raw.get("model") or {})
        arch = model.get("architecture") or "qwen_image_21_7B"
        model["architecture"] = arch
        # Apply the real WanGP model handler's query_model_def — the same model_def Studio runtime receives.
        extra_def = qwen21_handler.query_model_def(arch, model)
        if isinstance(extra_def, dict):
            model.update(extra_def)

        settings = build_native_settings(model)
        assert isinstance(settings, list) and len(settings) >= 3
        keys = {d["key"] for d in settings}
        assert "prompt_enhancer" in keys

        mt = name[:-5]
        ports = node_ports({"type": "generate_image", "params": {"model_type": mt}}, {mt: model})
        assert "prompt" in ports and "output" in ports
        assert ports["output"]["direction"] == "out"

    # wan2gp-wanflow-ui package must not have been imported by native graph modules.
    assert not any("wan2gp_wanflow_ui" in key for key in sys.modules)
