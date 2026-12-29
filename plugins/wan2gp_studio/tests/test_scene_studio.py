"""Backend tests for the native Scene Studio engine, API and saved prompts."""
import json
import re
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

TESTS_DIR = Path(__file__).resolve().parent
PLUGIN_DIR = TESTS_DIR.parent
PLUGINS_ROOT = PLUGIN_DIR.parent
REPO_ROOT = PLUGINS_ROOT.parent
for entry in (str(PLUGIN_DIR), str(PLUGINS_ROOT), str(REPO_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from wan2gp_studio.plugin import WanGPStudioPlugin  # noqa: E402
from wan2gp_studio.scene_studio import default_form, handle_action, list_saves  # noqa: E402


def _client(tmp_path, configure=None):
    plugin = WanGPStudioPlugin()
    plugin.server_config = {
        "save_path": str(tmp_path / "out"),
        "workspaces_dir": str(tmp_path / "workspaces"),
    }
    plugin.get_resolution_choices = lambda current, md=None: ([("1024x1024", "1024x1024")], current or "1024x1024")
    if configure is not None:
        configure(plugin)
    outer = FastAPI()
    outer.mount("/cockpit", plugin.create_web_app())
    return TestClient(outer)


def test_schema_and_defaults():
    schema = default_form()
    assert schema["cast"] == "fm"
    assert schema["toys"] is False
    result = handle_action({"action": "new_scene", "form": schema})
    assert result["ok"] is True
    assert result["hasScene"] is True
    assert result["stages"]
    assert "subject_definitions:" in result["prompt"]
    assert result["meta"]["hasRecap"] is True
    assert result["meta"]["head"]
    assert result["state"]["nodes"]


def test_state_roundtrip_and_rerolls():
    form = default_form()
    first = handle_action({"action": "new_scene", "form": form})
    rerolled = handle_action({"action": "reroll_cam", "form": form, "state": first["state"]})
    assert rerolled["hasScene"] is True
    assert rerolled["prompt"] and rerolled["prompt"] != "Hit New scene."
    assert rerolled["state"]["nodes"]

    fixed = handle_action({"action": "fix_coherence", "form": form, "state": first["state"]})
    assert fixed["meta"]["lock"] is True

    ref = handle_action({"action": "fix_reference", "form": form, "state": first["state"]})
    assert "reference bound" in ref["meta"]["chips"]


def test_quick_toggle_force_and_bypass_refresh():
    form = default_form()
    first = handle_action({"action": "new_scene", "form": form})

    quick = handle_action({"action": "quick", "form": form, "params": {"kind": "bj"}})
    assert quick["stages"] == ["bj"]
    assert quick["form"]["useBj"] is True
    assert quick["form"]["mode"] == "single"

    forced = handle_action({
        "action": "toggle_force",
        "form": form,
        "params": {"forceId": "forceIntro", "useId": "useIntro"},
    })
    assert forced["form"]["forceIntro"] is True
    assert forced["form"]["useIntro"] is True
    assert "forced Intro" in forced["meta"]["head"]

    bypass_form = dict(first["form"])
    bypass_form["useInBypass"] = True
    bypass_form["inBypassText"] = "CUSTOM POSE BYPASS MARKER"
    refreshed = handle_action({"action": "refresh", "form": bypass_form, "state": first["state"]})
    assert "CUSTOM POSE BYPASS MARKER" in refreshed["prompt"]

    reset = handle_action({"action": "reset_defaults", "form": bypass_form, "state": first["state"]})
    assert reset["hasScene"] is False
    assert reset["prompt"] == "Hit New scene."
    assert reset["form"]["useInBypass"] is False


def test_api_schema_action_and_validation(tmp_path):
    client = _client(tmp_path)
    schema_response = client.get("/cockpit/api/scene-studio/schema")
    assert schema_response.status_code == 200
    schema = schema_response.json()
    assert schema["title"] == "H3 Scene Studio"
    assert schema["defaults"]["toys"] is False
    assert all(section.get("id") for section in schema["sections"])

    action = client.post("/cockpit/api/scene-studio/action", json={"action": "new_scene", "form": schema["defaults"]})
    assert action.status_code == 200
    body = action.json()
    assert body["ok"] is True and body["hasScene"] is True
    assert "subject_definitions:" in body["prompt"]

    bad_action = client.post("/cockpit/api/scene-studio/action", json={"action": "nope"})
    assert bad_action.status_code == 400
    assert "Неизвестное" in bad_action.json()["detail"]

    bad_kind = client.post("/cockpit/api/scene-studio/action", json={"action": "quick", "form": schema["defaults"], "params": {"kind": "bad"}})
    assert bad_kind.status_code == 400

    bad_force = client.post("/cockpit/api/scene-studio/action", json={"action": "toggle_force", "form": schema["defaults"], "params": {"forceId": "cast"}})
    assert bad_force.status_code == 400

    not_object = client.post("/cockpit/api/scene-studio/action", content="[]", headers={"content-type": "application/json"})
    assert not_object.status_code == 400
    invalid_json = client.post("/cockpit/api/scene-studio/action", content="{", headers={"content-type": "application/json"})
    assert invalid_json.status_code == 400


def test_saves_api_persists_under_studio_state_dir(tmp_path):
    client = _client(tmp_path)
    workspaces = tmp_path / "workspaces"

    empty = client.get("/cockpit/api/scene-studio/saves")
    assert empty.status_code == 200 and empty.json() == {"saves": []}

    rejected = client.post("/cockpit/api/scene-studio/saves", json={"text": "Hit New scene."})
    assert rejected.status_code == 400

    saved = client.post("/cockpit/api/scene-studio/saves", json={"text": "A generated scene prompt", "stages": ["bj", "sex"]})
    assert saved.status_code == 200
    item = saved.json()["item"]
    assert item["text"] == "A generated scene prompt"
    assert item["label"].startswith("bj+sex")
    assert len(saved.json()["saves"]) == 1

    state_file = workspaces / "studio" / "scene_studio_saves.json"
    assert state_file.is_file()
    assert json.loads(state_file.read_text(encoding="utf-8"))[0]["id"] == item["id"]
    # WorkspaceStore treats workspaces/*.json as manifests; saves must stay inside studio/.
    assert list(workspaces.glob("*.json")) == []

    second = client.post("/cockpit/api/scene-studio/saves", json={"text": "Second prompt"})
    assert second.status_code == 200
    assert len(second.json()["saves"]) == 2

    deleted = client.delete(f"/cockpit/api/scene-studio/saves/{item['id']}")
    assert deleted.status_code == 200
    assert [entry["id"] for entry in deleted.json()["saves"]] != [item["id"]]
    assert len(deleted.json()["saves"]) == 1

    cleared = client.delete("/cockpit/api/scene-studio/saves")
    assert cleared.status_code == 200 and cleared.json() == {"saves": []}
    assert list_saves(type("Runtime", (), {"history": type("History", (), {"state_dir": lambda self: workspaces / "studio"})()})()) == []


def test_saves_limit_and_label_sanitization(tmp_path):
    client = _client(tmp_path)
    payload = {"text": "x" * 10, "label": "<b>unsafe</b> label"}
    response = client.post("/cockpit/api/scene-studio/saves", json=payload)
    assert response.status_code == 200
    assert response.json()["item"]["label"] == "bunsafe/b label"
    for index in range(45):
        assert client.post("/cockpit/api/scene-studio/saves", json={"text": f"prompt {index}"}).status_code == 200
    saves = client.get("/cockpit/api/scene-studio/saves").json()["saves"]
    assert len(saves) == 40
    assert saves[0]["text"] == "prompt 44"


def _iter_options(schema):
    found = []

    def walk(node):
        if isinstance(node, dict):
            if "value" in node and "label" in node:
                found.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(schema)
    return found


def test_schema_russian_overlay_and_language_param(tmp_path):
    client = _client(tmp_path)
    ru = client.get("/cockpit/api/scene-studio/schema").json()
    en = client.get("/cockpit/api/scene-studio/schema?lang=en").json()
    assert en["sections"][0]["title"] == "People"
    assert ru["sections"][0]["title"] == "Люди"
    assert ru["title"] == "H3 Scene Studio"
    assert ru["defaults"] == en["defaults"]
    assert ru["fieldKinds"] == en["fieldKinds"]

    ru_options = _iter_options(ru)
    en_options = _iter_options(en)
    assert len(ru_options) == 1515
    assert [item["value"] for item in ru_options] == [item["value"] for item in en_options]
    assert all(str(item.get("desc") or "").strip() for item in ru_options)
    assert all(any("А" <= ch <= "я" or ch in "Ёё" for ch in str(item["desc"])) for item in ru_options)
    assert ru["texts"]["footer"] != en["texts"]["footer"]
    assert ru["sections"][0]["title"] != en["sections"][0]["title"]

    bad_lang = client.get("/cockpit/api/scene-studio/schema?lang=de")
    assert bad_lang.status_code == 400
    assert "ru" in bad_lang.json()["detail"] and "en" in bad_lang.json()["detail"]


def test_schema_russian_overlay_covers_all_display_strings(tmp_path):
    client = _client(tmp_path)
    ru = client.get("/cockpit/api/scene-studio/schema").json()
    cyrillic = re.compile("[А-Яа-яЁё]")

    def check(value, path):
        assert isinstance(value, str) and value.strip(), f"{path}: пустое значение"
        assert cyrillic.search(value), f"{path} не переведено: {value!r}"

    check(ru["subtitle"], "subtitle")
    assert ru["badge"].strip()
    for index, item in enumerate(ru["guide"]):
        check(item, f"guide[{index}]")
    for index, item in enumerate(ru["topActions"]):
        check(item["label"], f"topActions[{index}].label")
    for index, item in enumerate(ru["jump"]):
        check(item["label"], f"jump[{index}].label")
    for index, group in enumerate(ru["toolbar"]):
        check(group["label"], f"toolbar[{index}].label")
        for button_index, button in enumerate(group["buttons"]):
            check(button["label"], f"toolbar[{index}].buttons[{button_index}].label")
    for key in ("footer", "savedPrompts", "generate"):
        check(ru["texts"][key], f"texts.{key}")
    for key, value in ru["hints"].items():
        check(value, f"hints.{key}")
    check(ru["custom"]["hint"], "custom.hint")
    for index, subject in enumerate(ru["custom"]["subjects"]):
        check(subject["label"], f"custom.subjects[{index}].label")

    skip_keys = {
        "value", "id", "kind", "tone", "action", "mode", "sec", "use", "forceId", "useId",
        "type", "special", "defaults", "fieldKinds", "version",
    }

    def walk(node, path):
        if isinstance(node, dict):
            is_option = "value" in node and "label" in node
            for key, value in node.items():
                if key in skip_keys:
                    continue
                if key == "label" and is_option:
                    if not str(value).isdigit():
                        check(value, f"{path}.label")
                elif key == "desc":
                    check(value, f"{path}.desc")
                elif key in {"label", "cap", "hint", "note", "title", "placeholder"} and isinstance(value, str):
                    check(value, f"{path}.{key}")
                elif isinstance(value, (dict, list)):
                    walk(value, f"{path}.{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}[{index}]")

    walk(ru["sections"], "sections")


def test_saves_refs_validation_and_persistence(tmp_path):
    client = _client(tmp_path)
    saved = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Scene with refs", "refs": ["images/a.png", " images/b.png ", "images/a.png"]},
    )
    assert saved.status_code == 200
    assert saved.json()["item"]["refs"] == ["images/a.png", "images/b.png"]

    listed = client.get("/cockpit/api/scene-studio/saves")
    assert listed.json()["saves"][0]["refs"] == ["images/a.png", "images/b.png"]

    saved_without_refs = client.post("/cockpit/api/scene-studio/saves", json={"text": "Legacy style"})
    assert saved_without_refs.status_code == 200
    assert saved_without_refs.json()["item"]["refs"] == []

    too_many = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Too many", "refs": [f"images/{index}.png" for index in range(10)]},
    )
    assert too_many.status_code == 400
    assert "9" in too_many.json()["detail"]

    bad_refs = client.post("/cockpit/api/scene-studio/saves", json={"text": "Bad", "refs": "images/a.png"})
    assert bad_refs.status_code == 400

    saved_start = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Scene with start", "startImage": " images/frame.png "},
    )
    assert saved_start.status_code == 200
    assert saved_start.json()["item"]["startImage"] == "images/frame.png"
    object_start = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Scene with object start", "startImage": {"path": "images/object.png"}},
    )
    assert object_start.status_code == 200
    assert object_start.json()["item"]["startImage"] == "images/object.png"
    assert "startImage" not in client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Scene without start"},
    ).json()["item"]
    assert client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Bad start", "startImage": ["images/a.png"]},
    ).status_code == 400

    state_file = tmp_path / "workspaces" / "studio" / "scene_studio_saves.json"
    stored = json.loads(state_file.read_text(encoding="utf-8"))
    assert any(entry.get("refs") == ["images/a.png", "images/b.png"] for entry in stored)
    assert any(entry.get("startImage") == "images/frame.png" for entry in stored)


def test_saves_pose_validation_and_persistence(tmp_path):
    client = _client(tmp_path)
    pose = {
        "modelType": "minimax_h3_ref2va",
        "targetKey": "image_start",
        "applyMode": "image_start",
        "mapKind": "pose",
        "path": "images/pose-map.png",
        "mediaId": "media-1",
        "name": "pose-map.png",
        "record": {
            "version": 1,
            "mapKind": "pose",
            "applyMode": "image_start",
            "targetKey": "image_start",
            "rendered": {"mediaId": "media-1", "path": "images/pose-map.png", "at": 1},
        },
    }
    saved = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Scene with pose", "pose": pose},
    )
    assert saved.status_code == 200
    item = saved.json()["item"]
    assert item["pose"]["path"] == "images/pose-map.png"
    assert item["pose"]["record"]["version"] == 1

    listed = client.get("/cockpit/api/scene-studio/saves").json()["saves"]
    assert listed[0]["pose"]["modelType"] == "minimax_h3_ref2va"

    legacy = client.post("/cockpit/api/scene-studio/saves", json={"text": "Prompt only"})
    assert legacy.status_code == 200
    assert "pose" not in legacy.json()["item"]

    bad_pose = client.post("/cockpit/api/scene-studio/saves", json={"text": "Bad pose", "pose": "images/p.png"})
    assert bad_pose.status_code == 400
    missing_path = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "No path", "pose": {"modelType": "m", "record": {"version": 1}}},
    )
    assert missing_path.status_code == 400

    extra_pose = {
        **pose,
        "path": "images/pose-map-2.png",
        "name": "pose-map-2.png",
        "record": {
            **pose["record"],
            "rendered": {"mediaId": "media-2", "path": "images/pose-map-2.png", "at": 2},
        },
    }
    saved_extra = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Scene with extra poses", "pose": pose, "extraPoses": [extra_pose]},
    )
    assert saved_extra.status_code == 200
    assert saved_extra.json()["item"]["extraPoses"][0]["path"] == "images/pose-map-2.png"
    listed_extra = client.get("/cockpit/api/scene-studio/saves").json()["saves"]
    assert listed_extra[0]["extraPoses"][0]["record"]["version"] == 1

    too_many_poses = client.post(
        "/cockpit/api/scene-studio/saves",
        json={
            "text": "Too many poses",
            "extraPoses": [{**extra_pose, "path": f"images/pose-{index}.png"} for index in range(4)],
        },
    )
    assert too_many_poses.status_code == 400
    assert "3" in too_many_poses.json()["detail"]
    bad_extras = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Bad extras", "extraPoses": "images/p.png"},
    )
    assert bad_extras.status_code == 400

    bound = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Bound pose", "pose": {**pose, "subject": "<Subject 2>"}},
    )
    assert bound.status_code == 200
    assert bound.json()["item"]["pose"]["subject"] == "<Subject 2>"
    bad_subject = client.post(
        "/cockpit/api/scene-studio/saves",
        json={"text": "Bad subject", "pose": {**pose, "subject": "Alice"}},
    )
    assert bad_subject.status_code == 400
    assert "pose.subject" in bad_subject.json()["detail"]

    state_file = tmp_path / "workspaces" / "studio" / "scene_studio_saves.json"
    stored = json.loads(state_file.read_text(encoding="utf-8"))
    assert any(entry.get("pose", {}).get("path") == "images/pose-map.png" for entry in stored)
    assert any(entry.get("extraPoses", [{}])[0].get("path") == "images/pose-map-2.png" for entry in stored)
    assert any(entry.get("pose", {}).get("subject") == "<Subject 2>" for entry in stored)


class _FakeEnhanceSession:
    def __init__(self):
        self._state = {"active_form": "add", "all_settings": {}, "untouched": True}

    def merge_settings_with_defaults(self, inputs):
        return {
            "model_type": inputs["model_type"],
            "prompt": inputs["prompt"],
            "seed": 7,
            "resolution": "1024x1024",
            "duration_seconds": 5,
        }


def _configure_enhancer(plugin, *, engine=None, enabled=1):
    session = _FakeEnhanceSession()
    plugin._get_session = lambda: session
    plugin.server_config["enhancer_enabled"] = enabled
    plugin.get_model_def = lambda model_type: (
        {
            "model_type": model_type,
            "audio_only": False,
            "prompt_enhancer_def": {"selection": ["T", "TI", "T1", "TI1"]},
        }
        if model_type == "fake_h3_ref2va"
        else None
    )
    plugin.get_prompt_enhancer_choices = lambda model_def, **kwargs: (
        [("Текст", "T"), ("Текст + изображение", "TI")],
        "T",
        None,
    )
    plugin.exec_prompt_enhancer_engine = lambda *args, **kwargs: None
    calls = {"engine": []}

    def default_engine(state, prompt, alt_prompt, mode, multi_images_gen_type, multi_prompts_gen_type, overrides, video_prompt_type, image_prompt_type, audio_prompt_type, progress=None):
        calls["engine"].append({
            "state": state,
            "prompt": prompt,
            "alt_prompt": alt_prompt,
            "mode": mode,
            "multi_images_gen_type": multi_images_gen_type,
            "multi_prompts_gen_type": multi_prompts_gen_type,
            "overrides": overrides,
            "video_prompt_type": video_prompt_type,
            "image_prompt_type": image_prompt_type,
            "audio_prompt_type": audio_prompt_type,
            "progress": progress,
        })
        return ("ENHANCED: " + prompt, "", "ENHANCED: " + prompt)

    plugin.enhance_prompt = engine or default_engine
    return session, calls


def test_enhance_status_and_disabled_guard(tmp_path):
    def configure(plugin):
        _configure_enhancer(plugin, enabled=0)

    client = _client(tmp_path, configure)
    status = client.get("/cockpit/api/scene-studio/enhance/status")
    assert status.status_code == 200
    assert status.json()["enabled"] is False
    assert "выключен" in status.json()["reason"]

    response = client.post(
        "/cockpit/api/scene-studio/enhance",
        json={"prompt": "A scene", "model_type": "fake_h3_ref2va"},
    )
    assert response.status_code == 409
    assert "выключен" in response.json()["detail"]


def test_enhance_success_isolated_state_and_validation(tmp_path):
    holder = {}

    def configure(plugin):
        holder["session"], holder["calls"] = _configure_enhancer(plugin, enabled=1)

    client = _client(tmp_path, configure)
    status = client.get("/cockpit/api/scene-studio/enhance/status")
    assert status.json() == {"enabled": True, "reason": None}

    response = client.post(
        "/cockpit/api/scene-studio/enhance",
        json={"prompt": "  A scene  ", "model_type": "fake_h3_ref2va"},
    )
    assert response.status_code == 200
    assert response.json() == {"prompt": "ENHANCED: A scene"}
    call = holder["calls"]["engine"][0]
    assert call["mode"] == "T"
    assert call["prompt"] == "A scene"
    assert call["alt_prompt"] == ""
    assert call["video_prompt_type"] == ""
    assert call["image_prompt_type"] == ""
    assert call["audio_prompt_type"] == ""
    assert call["progress"] is not None
    scoped = call["state"]["all_settings"]["fake_h3_ref2va"]
    assert scoped["model_type"] == "fake_h3_ref2va"
    assert scoped["prompt"] == "A scene"
    assert scoped["prompt_enhancer"] == "T"
    assert scoped["seed"] == 7
    assert scoped["resolution"] == "1024x1024"
    assert call["state"]["active_form"] == "add"
    assert call["state"]["model_type"] == "fake_h3_ref2va"
    assert holder["session"]._state == {"active_form": "add", "all_settings": {}, "untouched": True}

    context_response = client.post(
        "/cockpit/api/scene-studio/enhance",
        json={
            "prompt": "A scene",
            "model_type": "fake_h3_ref2va",
            "context": "Control map: openpose pose; follow framing.",
        },
    )
    assert context_response.status_code == 200
    assert context_response.json() == {
        "prompt": "ENHANCED: A scene\n\nControl guidance: Control map: openpose pose; follow framing."
    }
    context_call = holder["calls"]["engine"][-1]
    assert context_call["prompt"].startswith("A scene\n\nControl guidance:")
    bad_context = client.post(
        "/cockpit/api/scene-studio/enhance",
        json={"prompt": "A scene", "model_type": "fake_h3_ref2va", "context": ["bad"]},
    )
    assert bad_context.status_code == 400

    empty = client.post("/cockpit/api/scene-studio/enhance", json={"prompt": "   ", "model_type": "fake_h3_ref2va"})
    assert empty.status_code == 400
    missing_model = client.post("/cockpit/api/scene-studio/enhance", json={"prompt": "A scene"})
    assert missing_model.status_code == 400
    unknown_model = client.post(
        "/cockpit/api/scene-studio/enhance",
        json={"prompt": "A scene", "model_type": "missing_model"},
    )
    assert unknown_model.status_code == 400


def test_enhance_busy_and_engine_failure(tmp_path):
    from wan2gp_studio.scene_studio import enhance as enhance_module

    def failing_engine(*args, **kwargs):
        raise RuntimeError("boom")

    def configure(plugin):
        _configure_enhancer(plugin, engine=failing_engine, enabled=1)

    client = _client(tmp_path, configure)
    failed = client.post(
        "/cockpit/api/scene-studio/enhance",
        json={"prompt": "A scene", "model_type": "fake_h3_ref2va"},
    )
    assert failed.status_code == 500
    assert "Prompt Enhancer" in failed.json()["detail"]

    assert enhance_module._ENHANCE_LOCK.acquire(blocking=False)
    try:
        busy = client.post(
            "/cockpit/api/scene-studio/enhance",
            json={"prompt": "A scene", "model_type": "fake_h3_ref2va"},
        )
    finally:
        enhance_module._ENHANCE_LOCK.release()
    assert busy.status_code == 409
    assert "уже выполняется" in busy.json()["detail"]


def test_history_api_persists_dedupes_and_validates(tmp_path):
    client = _client(tmp_path)
    workspaces = tmp_path / "workspaces"
    assert client.get("/cockpit/api/scene-studio/history").json() == {"history": []}

    pose = {
        "modelType": "minimax_h3_ref2va",
        "targetKey": "image_start",
        "applyMode": "image_start",
        "mapKind": "pose",
        "path": "images/pose-map.png",
        "mediaId": "media-1",
        "name": "pose-map.png",
        "record": {
            "version": 1,
            "mapKind": "pose",
            "applyMode": "image_start",
            "targetKey": "image_start",
            "rendered": {"mediaId": "media-1", "path": "images/pose-map.png", "at": 1},
        },
        "subject": "<Subject 1>",
    }
    payload = {
        "id": "client-hist-1",
        "at": 1767000000000,
        "label": "Enhanced <one>",
        "form": {"cast": "fm", "toys": True},
        "text": "Scene with history",
        "refs": ["images/a.png", "images/a.png", "images/b.png"],
        "startImage": "images/start.png",
        "pose": pose,
        "result": {
            "jobId": "job-1",
            "modelType": "minimax_h3_ref2va",
            "modelName": "H3",
            "kind": "video",
            "path": "out/clip.mp4",
            "at": 1767000000123,
        },
    }
    created = client.post("/cockpit/api/scene-studio/history", json=payload)
    assert created.status_code == 200
    item = created.json()["item"]
    assert item["id"] == "client-hist-1"
    assert item["at"] == 1767000000000
    assert item["label"] == "Enhanced one"
    assert item["form"]["cast"] == "fm"
    assert item["form"]["toys"] is True
    assert item["text"] == "Scene with history"
    assert item["refs"] == ["images/a.png", "images/b.png"]
    assert item["startImage"] == "images/start.png"
    assert item["pose"]["path"] == "images/pose-map.png"
    assert item["result"] == {
        "jobId": "job-1",
        "modelType": "minimax_h3_ref2va",
        "modelName": "H3",
        "kind": "video",
        "path": "out/clip.mp4",
        "at": 1767000000123,
    }

    state_file = workspaces / "studio" / "scene_studio_history.json"
    stored = json.loads(state_file.read_text(encoding="utf-8"))
    assert [entry["id"] for entry in stored] == ["client-hist-1"]
    assert list(workspaces.glob("*.json")) == []

    duplicate = client.post(
        "/cockpit/api/scene-studio/history",
        json={**payload, "id": "client-hist-2", "label": "Duplicate snapshot"},
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["item"]["id"] == "client-hist-1"
    assert len(duplicate.json()["history"]) == 1

    second = client.post(
        "/cockpit/api/scene-studio/history",
        json={
            "id": "client-hist-2",
            "at": 1767000001000,
            "label": "Variation",
            "form": {"cast": "mf"},
            "text": "Second prompt",
            "refs": [],
            "result": None,
        },
    )
    assert second.status_code == 200
    assert [entry["id"] for entry in second.json()["history"]] == ["client-hist-2", "client-hist-1"]
    assert second.json()["item"]["result"] is None
    assert "pose" not in second.json()["item"]
    assert "startImage" not in second.json()["item"]

    reloaded = _client(tmp_path)
    listed = reloaded.get("/cockpit/api/scene-studio/history").json()["history"]
    assert [entry["id"] for entry in listed] == ["client-hist-2", "client-hist-1"]
    assert listed[1]["startImage"] == "images/start.png"
    assert listed[1]["pose"]["record"]["version"] == 1
    assert listed[1]["pose"]["subject"] == "<Subject 1>"

    # Invalid entries are rejected instead of poisoning storage.
    assert client.post("/cockpit/api/scene-studio/history", json={"label": "x", "form": {}}).status_code == 400
    assert client.post("/cockpit/api/scene-studio/history", json={"label": "x", "text": 5}).status_code == 400
    assert client.post("/cockpit/api/scene-studio/history", json={"text": "x", "label": ""}).status_code == 400
    assert client.post("/cockpit/api/scene-studio/history", json={"label": "x", "text": "t", "refs": "images/a.png"}).status_code == 400
    assert client.post("/cockpit/api/scene-studio/history", json={"label": "x", "text": "t", "pose": "images/p.png"}).status_code == 400
    assert client.post(
        "/cockpit/api/scene-studio/history",
        json={"label": "x", "text": "t", "pose": {**pose, "subject": "nope"}},
    ).status_code == 400
    assert client.post(
        "/cockpit/api/scene-studio/history",
        json={"label": "x", "text": "t", "result": {"jobId": 1}},
    ).status_code == 400
    assert client.post(
        "/cockpit/api/scene-studio/history",
        json={"label": "x", "text": "t", "result": {"jobId": "j"}},
    ).status_code == 400
    assert client.post(
        "/cockpit/api/scene-studio/history",
        json={"label": "x", "text": "t", "startImage": ["images/start.png"]},
    ).status_code == 400

    deleted = client.delete("/cockpit/api/scene-studio/history/client-hist-1")
    assert deleted.status_code == 200
    assert [entry["id"] for entry in deleted.json()["history"]] == ["client-hist-2"]

    cleared = client.delete("/cockpit/api/scene-studio/history")
    assert cleared.status_code == 200 and cleared.json() == {"history": []}
    assert json.loads(state_file.read_text(encoding="utf-8")) == []


def test_history_caps_entries_and_ignores_corrupt_storage(tmp_path):
    client = _client(tmp_path)
    state_file = tmp_path / "workspaces" / "studio" / "scene_studio_history.json"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text("{bad json", encoding="utf-8")
    assert client.get("/cockpit/api/scene-studio/history").json() == {"history": []}

    for index in range(22):
        response = client.post(
            "/cockpit/api/scene-studio/history",
            json={
                "id": f"hist-{index}",
                "at": 1767000000000 + index,
                "label": f"Version {index}",
                "form": {"cast": "fm"},
                "text": f"prompt {index}",
            },
        )
        assert response.status_code == 200
    listed = client.get("/cockpit/api/scene-studio/history").json()["history"]
    assert len(listed) == 20
    assert listed[0]["text"] == "prompt 21"
    assert listed[-1]["text"] == "prompt 2"


def test_scene_meta_round_trip(tmp_path):
    client = _client(tmp_path)
    meta = {"version": 2, "poses": [], "references": [
        {"id": "a", "path": "images/a.png", "enabled": True, "roles": ["face"]}
    ]}
    data = {"text": "Scene metadata", "label": "Snapshot", "form": {},
            "refs": ["images/a.png"], "sceneMeta": meta}
    for key in ("saves", "history"):
        url = "/cockpit/api/scene-studio/" + key
        assert client.post(url, json=data).status_code == 200
        assert client.get(url).json()[key][0]["sceneMeta"] == meta
        assert client.post(url, json={**data, "sceneMeta": {"version": 3}}).status_code == 400
