"""Tests for Studio native graph IR, ports, topological order, legacy migration and stores."""
import json
import os
import sys
from pathlib import Path

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
PLUGINS_ROOT = os.path.dirname(PLUGIN_DIR)
REPO_ROOT = os.path.dirname(PLUGINS_ROOT)
for _p in (PLUGINS_ROOT, REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from wan2gp_studio.graph.ir import (  # noqa: E402
    SCHEMA,
    node_ports,
    normalize_graph,
    normalize_legacy_graph,
    ports_compatible,
    topological_order,
    validate_graph,
)
from wan2gp_studio.graph.store import GraphStore, BlockStore, slugify  # noqa: E402
from wan2gp_studio.graph.comfy import (  # noqa: E402
    GraphImportError,
    export_comfyui_ui,
    import_payload,
)
from wan2gp_studio.graph.templates import build_templates  # noqa: E402


def _simple_chain():
    return {
        "schema": SCHEMA,
        "name": "chain",
        "nodes": [
            {"id": "t1", "type": "text", "params": {"text": "hello"}},
            {"id": "g1", "type": "generate_image", "params": {"model_type": "fake_img", "prompt": "{{t1.text}}"}},
            {"id": "g2", "type": "generate_image", "params": {"model_type": "fake_img"}},
        ],
        "edges": [
            {"id": "e1", "source": {"node": "t1", "port": "text"}, "target": {"node": "g1", "port": "prompt"}},
            {"id": "e2", "source": {"node": "g1", "port": "output"}, "target": {"node": "g2", "port": "image_start"}},
        ],
    }


def test_topological_order_and_cycle_detection():
    g = _simple_chain()
    order = topological_order(normalize_graph(g))
    assert order.index("t1") < order.index("g1") < order.index("g2")

    cyclic = _simple_chain()
    cyclic["edges"].append({"id": "back", "source": {"node": "g2", "port": "output"}, "target": {"node": "t1", "port": "prompt"}})
    with pytest.raises(ValueError) as exc:
        topological_order(normalize_graph(cyclic))
    assert "cycle" in str(exc.value).lower()
    assert "g2" in str(exc.value)
    v = validate_graph(cyclic)
    assert v["ok"] is False and v["errors"]


def test_ports_and_compatibility_rules():
    model_def = {"image_prompt_types_allowed": "S", "image_outputs": True}
    gnode = {"id": "v", "type": "generate_video", "params": {"model_type": "vid1"}}
    ports = node_ports(gnode, {"vid1": model_def})
    assert "image_start" in ports and ports["image_start"]["attachment"] == "image_start"
    assert ports["prompt"]["direction"] == "in" and ports["output"]["type"] == "video"
    # generation requires model_type in validation
    assert validate_graph({"nodes": [{"id": "x", "type": "generate_image", "params": {}}], "edges": []})["ok"] is False

    img_out = {"direction": "out", "type": "image"}
    img_in = {"direction": "in", "type": "image"}
    txt_in = {"direction": "in", "type": "text"}
    cfg_in = {"direction": "in", "type": "config", "config_kind": "resolution"}
    assert ports_compatible(img_out, img_in) is True
    assert ports_compatible(img_out, txt_in) is False
    assert ports_compatible({"direction": "out", "type": "config", "config_kind": "lora"}, cfg_in) is False
    assert ports_compatible({"direction": "out", "type": "config", "config_kind": "resolution"}, cfg_in) is True

    # Incompatible edge (image output into prompt input) fails validation.
    bad = {
        "nodes": [
            {"id": "a", "type": "input_image", "params": {"path": "/tmp/a.png"}},
            {"id": "b", "type": "generate_image", "params": {"model_type": "m"}},
        ],
        "edges": [{"id": "e", "source": {"node": "a", "port": "image"}, "target": {"node": "b", "port": "prompt"}}],
    }
    assert validate_graph(bad)["ok"] is False


def test_legacy_migration_and_aliases():
    legacy = {
        "schema": "wan2gp-wanflow-ui",
        "name": "Legacy graph",
        "settings": {"unload_on_model_change": True},
        "nodes": [
            {"id": "im", "type": "input_image", "params": {"path": "/tmp/in.png"}},
            {"id": "p", "type": "prompt", "params": {"text": "legacy prompt"}},
            {"id": "v", "type": "generate_video", "params": {"model_type": "vid", "prompt": "x"}},
        ],
        "edges": [
            {"id": "e1", "source": {"node": "im", "port": "image"}, "target": {"node": "v", "port": "image"}},
        ],
    }
    norm, report = normalize_legacy_graph(legacy)
    assert report["migrated"] is True and report["from_schema"] == "wan2gp-wanflow-ui"
    assert norm["schema"] == SCHEMA
    types = {n["type"] for n in norm["nodes"]}
    assert "text" in types and "prompt" not in types
    assert norm["edges"][0]["target"]["port"] == "image_start"
    assert norm["graph_settings"].get("unload_on_model_change") is True
    assert validate_graph(norm)["ok"] is True

    # Path-like payloads still normalize schema fields safely.
    g = normalize_graph({"schema": SCHEMA, "nodes": [{"id": "n1", "type": "prompt", "params": {"text": "hi"}}], "edges": []})
    assert g["nodes"][0]["type"] == "text"


def test_store_slug_and_path_traversal_protection(tmp_path):
    store = GraphStore(tmp_path / "graphs")
    assert slugify("../../evil name.txt") == "evil-name-txt"
    assert "." not in slugify("../../evil")

    saved = store.save({"name": "My Graph", "nodes": [], "edges": []})
    slug = saved["slug"]
    assert store.load(slug)["slug"] == slug
    assert store.delete(slug) is True
    assert store.load(slug) is None

    for bad in ("../../outside", "..", "a/b", "a\\b", ".hidden"):
        with pytest.raises(ValueError):
            store.load(bad)
        with pytest.raises(ValueError):
            store.delete(bad)
    # ensure nothing escaped root
    assert not (tmp_path / "outside.json").exists()


def test_comfy_export_import_roundtrip_and_partial_unsupported(tmp_path):
    graph = _simple_chain()
    comfy = export_comfyui_ui(graph)
    restored, report = import_payload(comfy)
    assert report["format"] == "comfyui-ui"
    assert {n["type"] for n in restored["nodes"]} == {"text", "generate_image"}
    restored_by_type = {n["type"]: n for n in restored["nodes"] if n["type"] == "generate_image"}
    assert restored_by_type["generate_image"]["params"]["model_type"] == "fake_img"

    # Mixed ComfyUI UI with an unsupported node class: partial import keeps supported nodes and lists unsupported.
    mixed = {
        "nodes": [
            {"id": 1, "type": "text", "pos": [10, 20], "widgets_values": ["partial ok"], "properties": {}},
            {"id": 2, "type": "KSampler", "pos": [300, 20], "widgets_values": [], "properties": {}},
        ],
        "links": [[1, 1, 0, 2, 0, "TEXT"]],
    }
    part_graph, part_report = import_payload(mixed)
    assert part_report["partial"] is True
    assert any(item["class_type"] == "KSampler" for item in part_report["unsupported_nodes"])
    assert len(part_graph["nodes"]) == 1 and part_graph["nodes"][0]["type"] == "text"
    assert validate_graph(part_graph)["ok"] is True

    with pytest.raises(GraphImportError):
        import_payload({"schema": "unknown", "foo": "bar"})


def test_all_templates_are_valid_studio_ir():
    templates = build_templates()
    assert len(templates) >= 6
    for item in templates:
        v = validate_graph(item["graph"])
        assert v["ok"] is True, f"Template {item['id']} invalid: {v['errors']}"


def test_model_aware_ports_follow_wan2gp_media_inputs():
    model_defs = {
        "kontext_img": {
            "model_type": "kontext_img",
            "image_outputs": True,
            "metadata": {
                "media_inputs": {
                    "image": {"start": False, "end": False, "reference": True, "control": False, "mask": True},
                    "video": {"control": False, "continue": False},
                    "audio": {"prompt": False, "reference": False},
                }
            },
        },
        "qwen_edit": {
            "model_type": "qwen_edit",
            "image_outputs": True,
            "metadata": {
                "media_inputs": {
                    "image": {"start": False, "end": False, "reference": True, "control": True, "mask": True},
                    "video": {"control": False, "continue": False},
                    "audio": {"prompt": False, "reference": False},
                }
            },
        },
        "i2v_only": {
            "model_type": "i2v_only",
            "image_outputs": False,
            "image_prompt_types_allowed": "SE",
            "metadata": {
                "media_inputs": {
                    "image": {"start": True, "end": True, "reference": False, "control": False, "mask": False},
                    "video": {"control": True, "continue": True},
                    "audio": {"prompt": False, "reference": False},
                }
            },
        },
        "t2v_plain": {
            "model_type": "t2v_plain",
            "image_outputs": False,
            "metadata": {
                "media_inputs": {
                    "image": {"start": False, "end": False, "reference": False, "control": False, "mask": False},
                    "video": {"control": False, "continue": False},
                    "audio": {"prompt": False, "reference": False},
                }
            },
        },
        "av_video": {
            "model_type": "av_video",
            "metadata": {
                "media_inputs": {
                    "image": {"start": True, "end": True, "reference": True, "control": False, "mask": False},
                    "video": {"control": True, "continue": True},
                    "audio": {"prompt": True, "reference": True},
                }
            },
        },
        "audio_only": {
            "model_type": "audio_only",
            "audio_only": True,
            "any_audio_prompt": True,
        },
    }

    kontext_ports = node_ports({"type": "generate_image", "params": {"model_type": "kontext_img"}}, model_defs)
    assert "image_refs" in kontext_ports
    assert "image_start" not in kontext_ports
    assert "image_end" not in kontext_ports
    assert "image_guide" not in kontext_ports

    qwen_ports = node_ports({"type": "generate_image", "params": {"model_type": "qwen_edit"}}, model_defs)
    assert "image_guide" in qwen_ports and "image_refs" in qwen_ports
    assert "image_start" not in qwen_ports and "image_end" not in qwen_ports

    i2v_ports = node_ports({"type": "generate_video", "params": {"model_type": "i2v_only"}}, model_defs)
    assert {"image_start", "image_end", "video_guide"} <= set(i2v_ports.keys())
    assert "image_guide" not in i2v_ports and "image_refs" not in i2v_ports and "audio_guide" not in i2v_ports

    t2v_ports = node_ports({"type": "generate_video", "params": {"model_type": "t2v_plain"}}, model_defs)
    assert "video_guide" not in t2v_ports and "image_start" not in t2v_ports

    av_ports = node_ports({"type": "generate_video", "params": {"model_type": "av_video"}}, model_defs)
    assert {"image_start", "image_end", "image_refs", "video_guide", "audio_guide"} <= set(av_ports.keys())
    assert "image_guide" not in av_ports

    audio_ports = node_ports({"type": "generate_audio", "params": {"model_type": "audio_only"}}, model_defs)
    assert {"prompt", "audio_guide", "lora_stack", "sampling_config", "attention_config", "output"} == set(audio_ports.keys())

    # Validation enforces model-aware ports: image_start is valid on av_video, rejected on kontext_img.
    ok_graph = {
        "nodes": [
            {"id": "src", "type": "input_image", "params": {"path": "/tmp/a.png"}},
            {"id": "dst", "type": "generate_video", "params": {"model_type": "av_video"}},
        ],
        "edges": [{"id": "e1", "source": {"node": "src", "port": "image"}, "target": {"node": "dst", "port": "image_start"}}],
    }
    assert validate_graph(ok_graph, model_defs)["ok"] is True

    bad_graph = {
        "nodes": [
            {"id": "src", "type": "input_image", "params": {"path": "/tmp/a.png"}},
            {"id": "dst", "type": "generate_image", "params": {"model_type": "kontext_img"}},
        ],
        "edges": [{"id": "e1", "source": {"node": "src", "port": "image"}, "target": {"node": "dst", "port": "image_start"}}],
    }
    bad_val = validate_graph(bad_graph, model_defs)
    assert bad_val["ok"] is False
    assert any("image_start" in err for err in bad_val["errors"])

