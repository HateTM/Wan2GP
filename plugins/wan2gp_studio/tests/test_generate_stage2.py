"""Stage 2 backend checks: native_settings custom controls, enhancer and GIF upload."""
import base64
import os
import sys
from io import BytesIO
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

from wan2gp_studio.graph.native_settings import build_native_settings  # noqa: E402
from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402

# Minimal valid 1x1 GIF89a payload.
TINY_GIF = base64.b64decode(
    "R0lGODdhAQABAPAAAP///////ywAAAAAAQABAAACAkQBADs="
)


def test_custom_settings_descriptors_and_max_limit():
    model_def = {
        "image_outputs": True,
        "custom_settings": [
            {
                "id": "qwen21_kv_cache",
                "label": "KV Cache",
                "type": "dropdown",
                "default": "Disabled",
                "choices": [("Disabled", "Disabled"), ("INT8", "INT8")],
                "info": "Cache KV tensors.",
            },
            {"id": "tempo", "label": "Tempo", "type": "float", "min": 0.5, "max": 2.0, "inc": 0.05, "default": 1.0},
            {"name": "Steps Extra", "type": "int", "min": 1, "max": 50, "inc": 2, "default": 3},
            {"id": "pace", "label": "Pace custom", "type": "float", "min": 0.1, "max": 0.9, "inc": 0.1},
            {"id": "note", "type": "text", "default": "abc"},
            {"id": "sixth_ignored", "type": "text", "default": "x"},
            {"id": "seventh_ignored", "type": "text", "default": "y"},
        ],
    }
    items = build_native_settings(model_def)
    by_key = {item["key"]: item for item in items}

    kv = by_key["qwen21_kv_cache"]
    assert kv["custom"] is True
    assert kv["type"] == "string"
    assert kv["choices"] == [
        {"label": "Disabled", "value": "Disabled"},
        {"label": "INT8", "value": "INT8"},
    ]
    assert kv["description"] == "Cache KV tensors."

    tempo = by_key["tempo"]
    assert tempo["type"] == "number" and tempo["custom"] is True
    assert (tempo["min"], tempo["max"], tempo["step"]) == (0.5, 2.0, 0.05)

    assert by_key["steps_extra"]["type"] == "integer"
    assert by_key["steps_extra"]["step"] == 2

    # pace is declared in extra_settings too; our custom descriptor replaces the stub once.
    pace_entries = [item for item in items if item["key"] == "pace"]
    assert len(pace_entries) == 1
    assert pace_entries[0]["label"] == "Pace custom"
    assert pace_entries[0]["custom"] is True

    custom_keys = [item["key"] for item in items if item.get("custom")]
    assert len(custom_keys) == 5
    assert "sixth_ignored" not in by_key and "seventh_ignored" not in by_key
    assert "resolution" not in by_key and "video_length" not in by_key


def test_prompt_enhancer_choices_filter_modes_by_output():
    video_def = {
        "image_outputs": False,
        "prompt_enhancer_def": {
            "default": "",
            "labels": {
                "T": "Text",
                "TV": "Text + Video variant (same value T)",
                "TP": "Image-only variant",
                "TI": "Text+Image",
            },
        },
    }
    items = {item["key"]: item for item in build_native_settings(video_def)}
    enhancer = items["prompt_enhancer"]
    assert enhancer["default"] == ""
    assert [choice["value"] for choice in enhancer["choices"]] == ["", "T", "TI"]


def test_prompt_enhancer_not_added_when_only_disabled():
    model_def = {"prompt_enhancer_def": {"default": "", "labels": {}}}
    assert all(item["key"] != "prompt_enhancer" for item in build_native_settings(model_def))


def _plugin(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_PLUGINS_ROOT", str(tmp_path / "plugins-root"))
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "save_path": str(tmp_path / "out"),
        "image_save_path": str(tmp_path / "images"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    plugin.get_resolution_choices = lambda current, md=None: ([("1024x1024", "1024x1024")], "1024x1024")
    model_def = {
        "model_type": "fake_custom",
        "image_outputs": True,
        "custom_settings": [
            {"id": "my_mode", "label": "My Mode", "type": "dropdown", "choices": [("A", "a"), ("B", "b")], "default": "a"}
        ],
    }

    class Session:
        def get_model_def(self, model_type):
            return model_def if model_type == "fake_custom" else None

        def get_model_settings(self, model_type, include_selection=False, setting_id=None):
            return {"settings": []}

        def list_loras(self, model_type):
            return {"supported": True, "loras": []}

        def list_model_metadata(self, **kwargs):
            return [{"model_type": "fake_custom", "name": "Fake"}]

        def get_model_selection_metadata(self, model_type):
            return {}

        def get_model_schema(self, model_type):
            return {"metadata": {"main_output": ["image"]}}

        def get_default_settings(self, model_type):
            return {"model_type": model_type, "resolution": "1024x1024", "custom_settings": {"my_mode": "a"}}

    plugin._get_session = lambda: Session()
    return plugin


def test_model_endpoint_returns_custom_native_settings_and_resolution_choices(tmp_path, monkeypatch):
    client = TestClient(_plugin(tmp_path, monkeypatch).create_web_app())
    response = client.get("/api/models/fake_custom")
    assert response.status_code == 200
    body = response.json()
    assert body["resolution_choices"] == [{"label": "1024x1024", "value": "1024x1024"}]
    by_key = {item["key"]: item for item in body["native_settings"]}
    assert by_key["my_mode"]["custom"] is True
    assert by_key["my_mode"]["choices"] == [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]
    assert body["defaults"]["custom_settings"] == {"my_mode": "a"}


def test_gif_upload_accepted_as_image(tmp_path, monkeypatch):
    out_dir = tmp_path / "images"
    out_dir.mkdir()
    client = TestClient(_plugin(tmp_path, monkeypatch).create_web_app())
    response = client.post("/api/media/upload", files={"file": ("pixel.gif", TINY_GIF, "image/gif")})
    assert response.status_code == 200, response.text
    item = response.json()["item"]
    assert item["kind"] == "image"
    assert item["path"].lower().endswith(".gif")
    assert Path(item["path"]).is_file()
    assert item["width"] == 1 and item["height"] == 1
