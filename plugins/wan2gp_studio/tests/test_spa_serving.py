"""Tests for the in-place SPA cutover at /studio/ and native_settings without WanFlow UI."""
import json
import os
import re
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
for entry in (PLUGIN_DIR, PLUGINS_ROOT, REPO_ROOT):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from wan2gp_studio.plugin import _render_spa_html, WanGPStudioPlugin  # noqa: E402
from wan2gp_studio.graph.native_settings import build_native_settings  # noqa: E402


def _make_plugin(tmp_path, monkeypatch, model_def=None):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins-root"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {"save_path": str(tmp_path / "out")}
    plugin.get_resolution_choices = lambda current, md=None: ([("1024x1024", "1024x1024")], current or "1024x1024")
    model_def = model_def or {"model_type": "fake_model", "sample_solvers": [("Euler", "euler")], "tea_cache": True}

    class Session:
        def get_model_def(self, model_type):
            return model_def if model_type == model_def["model_type"] else None

        def get_model_settings(self, model_type, include_selection=False, setting_id=None):
            return {"settings": []}

        def list_loras(self, model_type):
            return {"supported": True, "loras": [], "count": 0}

        def list_model_metadata(self, **kwargs):
            return [{"model_type": model_def["model_type"]}]

        def get_model_selection_metadata(self, model_type):
            return {}

        def get_model_schema(self, model_type):
            return {"metadata": {}}

        def get_default_settings(self, model_type):
            return {"model_type": model_type, "resolution": "1024x1024"}

    plugin._get_session = lambda: Session()
    return plugin


def test_render_spa_html_replaces_marker_and_escapes(tmp_path):
    html_file = tmp_path / "index.html"
    html_file.write_text(f"<html><head><!--STUDIO_API_BASE_META--></head><body>ok</body></html>", encoding="utf-8")
    out = _render_spa_html(html_file, '/studio/api/?x="1"&y=<2>')
    assert "<!--STUDIO_API_BASE_META-->" not in out
    assert "&amp;" in out and "&lt;" in out and "&quot;" in out


def test_studio_spa_served_under_mount_with_correct_api_base(tmp_path, monkeypatch):
    plugin = _make_plugin(tmp_path, monkeypatch)
    spa_index = Path(PLUGIN_DIR) / "web" / "spa" / "index.html"
    if not spa_index.is_file():
        pytest.skip("web/spa is not built in this checkout (run npm run build)")
    outer = FastAPI()
    outer.mount("/studio", plugin.create_web_app())
    client = TestClient(outer)

    response = client.get("/studio/")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert '<meta name="studio-api-base" content="/studio/api/">' in response.text
    assert "<div id=\"root\"></div>" in response.text

    srcs = re.findall(r'src="(\./assets/[^"]+\.js)"', response.text)
    assert srcs, response.text[:500]
    asset = client.get("/studio/" + srcs[0][2:])
    assert asset.status_code == 200
    assert "javascript" in asset.headers["content-type"]


def test_model_detail_exposes_native_settings_without_wanflow(tmp_path, monkeypatch):
    model_def = {
        "model_type": "fake_model",
        "sample_solvers": [("Euler", "euler"), ("UniPC", "unipc")],
        "tea_cache": True,
    }
    client = TestClient(_make_plugin(tmp_path, monkeypatch, model_def).create_web_app())
    body = client.get("/api/models/fake_model").json()

    assert body["resolution_choices"] == [{"label": "1024x1024", "value": "1024x1024"}]
    keys = {item["key"] for item in body["native_settings"]}
    assert "sample_solver" in keys
    assert "skip_steps_cache_type" in keys
    assert "resolution" not in keys and "video_length" not in keys


def test_build_native_settings_from_real_default_json():
    path = Path(REPO_ROOT) / "defaults" / "qwen_image_21_turbo_7B.json"
    if not path.is_file():
        pytest.skip("defaults file missing")
    model_def = json.loads(path.read_text(encoding="utf-8"))["model"]
    items = build_native_settings(model_def)
    assert isinstance(items, list)
    assert all("key" in item and "type" in item for item in items)
