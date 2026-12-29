"""Tests for the in-place SPA cutover at /cockpit/ and native_settings without WanFlow UI."""
import json
import os
import re
import sys
import types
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

from wan2gp_studio.plugin import _render_spa_html, WanGPStudioPlugin, WEB_PATH, APP_TAB_ID  # noqa: E402
from wan2gp_studio.graph.ir import GENERATION_NODE_TYPES  # noqa: E402
from wan2gp_studio.graph.native_settings import build_native_settings  # noqa: E402
from wan2gp_studio.media_index import AUDIO_EXTENSIONS, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS  # noqa: E402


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
    out = _render_spa_html(html_file, '/cockpit/api/?x="1"&y=<2>')
    assert "<!--STUDIO_API_BASE_META-->" not in out
    assert "&amp;" in out and "&lt;" in out and "&quot;" in out


def test_studio_spa_served_under_mount_with_correct_api_base(tmp_path, monkeypatch):
    plugin = _make_plugin(tmp_path, monkeypatch)
    spa_index = Path(PLUGIN_DIR) / "web" / "spa" / "index.html"
    if not spa_index.is_file():
        pytest.skip("web/spa is not built in this checkout (run npm run build)")
    outer = FastAPI()
    outer.mount("/cockpit", plugin.create_web_app())
    client = TestClient(outer)

    response = client.get("/cockpit/")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    # The SPA is embedded in a WanGP tab: same-origin framing only.
    assert response.headers["x-frame-options"] == "SAMEORIGIN"
    assert "frame-ancestors 'self'" in response.headers["content-security-policy"]
    assert '<meta name="studio-api-base" content="/cockpit/api/">' in response.text
    assert "<div id=\"root\"></div>" in response.text

    srcs = re.findall(r'src="(\./assets/[^"]+\.js)"', response.text)
    assert srcs, response.text[:500]
    asset = client.get("/cockpit/" + srcs[0][2:])
    assert asset.status_code == 200
    assert "javascript" in asset.headers["content-type"]


def test_web_app_is_registered_at_cockpit(tmp_path, monkeypatch):
    """/studio belongs to the Omar92 "WanGP Studio" plugin; Cockpit must not claim it."""
    plugin = _make_plugin(tmp_path, monkeypatch)
    plugin.setup_ui()
    assert WEB_PATH == "/cockpit"
    assert [web_app.path for web_app in plugin._web_apps] == ["/cockpit"]
    assert plugin.name == "WanGP Cockpit"


def test_app_tab_and_navigation_match_plugin_metadata(tmp_path, monkeypatch):
    """WanGP builds the app's navigation entry at startup: it needs a tab and an app_url equal to WEB_PATH,
    otherwise the plugin fails to load. The tab embeds the SPA through the registered path."""
    import gradio as gr
    from shared.utils.plugins import plugin_navigation

    plugin = _make_plugin(tmp_path, monkeypatch)
    plugin.setup_ui()
    assert list(plugin.tabs) == [APP_TAB_ID]

    info = json.loads((Path(PLUGIN_DIR) / "plugin_info.json").read_text(encoding="utf-8"))
    assert info["app_url"] == WEB_PATH and info["fullscreen"] is True and info["uninstallable"] is False
    # The app navigation this entry relies on (app_url, fullscreen, embedded web views) exists since WanGP 19.0.
    assert info["wan2gp_version"] == "19.0"
    plugin.app_url = info["app_url"]
    plugin.fullscreen = info["fullscreen"]
    entry = plugin_navigation("wan2gp_studio", plugin, None)
    assert (entry.path, entry.tab_id, entry.fullscreen, entry.enabled) == (WEB_PATH, f"plugin_{APP_TAB_ID}", True, True)

    with gr.Blocks() as demo:
        plugin._build_app_tab()
    frames = [str(block.value) for block in demo.blocks.values() if isinstance(block, gr.HTML)]
    assert any(f'data-src="./{WEB_PATH.lstrip("/")}/?embedded=1"' in value for value in frames)


def test_sendto_bridge_script_targets_the_registered_web_path():
    """The bridge JS runs on the WanGP page and calls the API relative to the site root (no leading slash)."""
    from wan2gp_studio.plugin import SENDTO_BRIDGE_JS

    assert f'"{WEB_PATH.lstrip("/")}/api/sendto/"' in SENDTO_BRIDGE_JS
    assert "studio/api" not in SENDTO_BRIDGE_JS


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


def _frontend_source(*parts: str) -> str:
    return (Path(PLUGIN_DIR) / "frontend" / "src" / Path(*parts)).read_text(encoding="utf-8")


def test_frontend_generation_types_match_the_engine():
    """GraphInspector gives exactly these nodes the model form; the set must equal the engine's generation nodes."""
    block = re.search(r"const GENERATION_TYPES = new Set\(\[(.*?)\]\);", _frontend_source("features", "workflow", "GraphInspector.tsx"), re.S)
    assert block is not None
    assert set(re.findall(r'"([a-z_]+)"', block.group(1))) == GENERATION_NODE_TYPES


def test_client_media_extensions_match_the_server_lists():
    """A file the server cannot store (.avif once did) must be refused before it is uploaded."""
    block = re.search(r"export const EXTENSIONS: Record<MediaKind, string\[\]> = \{(.*?)\n\};", _frontend_source("features", "parameters", "mediaRoles.ts"), re.S)
    assert block is not None
    client = {kind: set(re.findall(r'"(\.[a-z0-9]+)"', items)) for kind, items in re.findall(r"(\w+): \[([^\]]*)\]", block.group(1))}
    # .gif is legitimately both an image and a video; the server indexes it as an image.
    assert client["image"] == IMAGE_EXTENSIONS
    assert client["video"] - {".gif"} == VIDEO_EXTENSIONS
    assert client["audio"] == AUDIO_EXTENSIONS


def test_release_model_returns_none_and_releases_through_the_host(monkeypatch):
    """Guards against leftovers of the removed WanFlow gate, which made this -> None method return a bool."""
    calls = []
    monkeypatch.setitem(sys.modules, "wgp", types.SimpleNamespace(release_model=lambda: calls.append("released")))
    plugin = WanGPStudioPlugin()
    plugin.app = types.SimpleNamespace(plugin_manager=types.SimpleNamespace(get_all_plugins=lambda: {}))
    assert plugin.release_model() is None
    assert calls == ["released"]


def test_scene_studio_page_served_under_mount(tmp_path, monkeypatch):
    """Scene Studio is a same-origin static page under /cockpit/, built from frontend/public."""
    plugin = _make_plugin(tmp_path, monkeypatch)
    page = Path(PLUGIN_DIR) / "web" / "spa" / "scene-studio.html"
    if not page.is_file():
        pytest.skip("web/spa is not built in this checkout (run npm run build)")
    outer = FastAPI()
    outer.mount("/cockpit", plugin.create_web_app())
    client = TestClient(outer)

    response = client.get("/cockpit/scene-studio.html")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-frame-options"] == "SAMEORIGIN"
    assert "frame-ancestors 'self'" in response.headers["content-security-policy"]
    assert "text/html" in response.headers["content-type"]
    assert "<title>H3 Scene Studio</title>" in response.text
    assert 'id="out"' in response.text
    assert "fonts.googleapis.com" not in response.text
