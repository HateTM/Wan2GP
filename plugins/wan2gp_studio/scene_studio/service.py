# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Server-side Scene Studio action engine and saves storage."""
from __future__ import annotations

import copy
import json
import os
import re
import threading
import time
from datetime import datetime
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from . import engine as E
from . import runtime as R

MAX_SAVES = 40
MAX_HISTORY = 20
MAX_PROMPT_CHARS = 200_000
MAX_LABEL_CHARS = 240
MAX_REFS = 9
MAX_REF_PATH_CHARS = 4096
MAX_POSE_JSON_CHARS = 100_000
MAX_POSE_NAME_CHARS = 256
MAX_POSE_SUBJECT_CHARS = 64
POSE_SUBJECT_PATTERN = re.compile(r"^<(?:Subject|Picture) \d+>$")
MAX_EXTRA_POSES = 3
QUICK_KINDS = ("intro", "tease", "hj", "bj", "breast", "sex", "cum")
_ACTIONS = {
    "new_scene",
    "ref_random",
    "full_random",
    "reset_defaults",
    "quick",
    "seq_keep",
    "reroll_cam",
    "reroll_act",
    "reroll_fin",
    "reroll_aud",
    "fix_coherence",
    "fix_reference",
    "refresh",
    "toggle_force",
}

_SCHEMA_PATH = Path(__file__).with_name("schema.json")
_SCHEMA_RU_PATH = Path(__file__).with_name("schema.ru.json")
_engine_lock = threading.RLock()
_saves_lock = threading.Lock()
_history_lock = threading.Lock()


class SceneStudioEngineError(RuntimeError):
    """Raised when the transpiled engine fails outside its own error handling."""


def _read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Schema file {path.name} must contain a JSON object.")
    return data


def _deep_overlay(base: Any, overlay: Any) -> Any:
    if isinstance(base, dict) and isinstance(overlay, dict):
        merged = copy.deepcopy(base)
        for key, value in overlay.items():
            if key in merged:
                merged[key] = _deep_overlay(merged[key], value)
            else:
                merged[key] = copy.deepcopy(value)
        return merged
    if isinstance(base, list) and isinstance(overlay, list):
        if len(base) == len(overlay):
            merged_list: list[Any] = []
            for base_item, overlay_item in zip(base, overlay):
                if isinstance(base_item, (dict, list)) and isinstance(overlay_item, (dict, list)):
                    merged_list.append(_deep_overlay(base_item, overlay_item))
                else:
                    merged_list.append(copy.deepcopy(overlay_item))
            return merged_list
        return copy.deepcopy(overlay)
    return copy.deepcopy(overlay)


@lru_cache(maxsize=4)
def _merged_schema(lang: str) -> dict[str, Any]:
    base = _read_json(_SCHEMA_PATH)
    if lang != "ru" or not _SCHEMA_RU_PATH.is_file():
        return base
    overlay = _read_json(_SCHEMA_RU_PATH)
    return _deep_overlay(base, overlay)


def load_schema(lang: str = "ru") -> dict[str, Any]:
    normalized = "en" if str(lang or "").lower().startswith("en") else "ru"
    return copy.deepcopy(_merged_schema(normalized))


def _field_kinds() -> dict[str, str]:
    kinds = load_schema().get("fieldKinds") or {}
    result = {str(key): str(value) for key, value in kinds.items()}
    result.setdefault("toys", "checkbox")
    return result


def default_form() -> dict[str, Any]:
    schema = load_schema()
    defaults = copy.deepcopy(schema.get("defaults") or {})
    defaults.setdefault("toys", False)
    return defaults


def _coerce_form(raw: Any) -> dict[str, Any]:
    values = default_form()
    kinds = _field_kinds()
    if not isinstance(raw, dict):
        return values
    for key, value in raw.items():
        if not isinstance(key, str) or key not in values:
            continue
        if kinds.get(key) == "checkbox":
            if isinstance(value, str):
                values[key] = value.strip().lower() in {"1", "true", "on", "yes"}
            else:
                values[key] = bool(value)
        else:
            values[key] = "" if value is None else str(value)
    return values


def _build_document(form: dict[str, Any]) -> tuple[R.FakeDocument, dict[str, R.FakeElement], R.FakeElement, R.FakeElement]:
    kinds = _field_kinds()
    doc = R.FakeDocument()
    elements: dict[str, R.FakeElement] = {}
    for key, value in form.items():
        kind = kinds.get(key, "text")
        if kind == "checkbox":
            element = R.FakeElement(key, value="", checked=bool(value), kind="checkbox")
        else:
            element = R.FakeElement(key, value="" if value is None else str(value), kind=kind)
        elements[key] = element
        doc.elements[key] = element
    default_out = str((load_schema().get("texts") or {}).get("defaultOut") or "Hit New scene.")
    out_el = R.FakeElement("out", value=default_out, kind="textarea")
    meta_el = R.FakeElement("meta", value="", kind="div")
    doc.elements["out"] = out_el
    doc.elements["meta"] = meta_el
    return doc, elements, out_el, meta_el


def _encode_value(value: Any, nodes: list[dict[str, Any]], seen: dict[int, int]) -> list[Any]:
    if isinstance(value, (R.AttrDict, dict)):
        identity = id(value)
        if identity in seen:
            return ["r", seen[identity]]
        index = len(nodes)
        seen[identity] = index
        nodes.append({"t": "obj", "v": {}})
        nodes[index]["v"] = {str(key): _encode_value(item, nodes, seen) for key, item in value.items() if not callable(item)}
        return ["r", index]
    if isinstance(value, (R.JSArray, list, tuple)):
        identity = id(value)
        if identity in seen:
            return ["r", seen[identity]]
        index = len(nodes)
        seen[identity] = index
        nodes.append({"t": "arr", "v": []})
        nodes[index]["v"] = [_encode_value(item, nodes, seen) for item in value if not callable(item)]
        return ["r", index]
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return ["p", None]
    if value is None or isinstance(value, (str, int, float, bool)):
        return ["p", value]
    return ["p", str(value)]


def _encode_state(state: Any) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    root = _encode_value(state, nodes, {})
    return {"root": root, "nodes": nodes}


def _decode_state(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return None
    nodes = payload.get("nodes")
    root = payload.get("root")
    if not isinstance(nodes, list) or not isinstance(root, list) or len(root) != 2:
        return None
    try:
        objects: list[Any] = []
        for node in nodes:
            if not isinstance(node, dict):
                return None
            kind = node.get("t")
            if kind == "obj":
                objects.append(R._obj({}))
            elif kind == "arr":
                objects.append(R._arr([]))
            else:
                return None

        def decode(token: Any) -> Any:
            if not isinstance(token, list) or len(token) != 2:
                return None
            kind, value = token
            if kind == "p":
                return value
            if kind == "r":
                index = int(value)
                if 0 <= index < len(objects):
                    return objects[index]
            return None

        for node, target in zip(nodes, objects):
            if node["t"] == "obj":
                raw = node.get("v")
                if not isinstance(raw, dict):
                    return None
                for key, token in raw.items():
                    target[str(key)] = decode(token)
            else:
                raw = node.get("v")
                if not isinstance(raw, list):
                    return None
                target.extend(decode(token) for token in raw)
        return decode(root)
    except Exception:
        return None


def _fresh_state() -> R.AttrDict:
    return R._obj({"cfg": None, "scene": None, "shots": R._arr([])})


def _scene_stages(state: Any) -> list[str]:
    try:
        scene = state.get("scene") if isinstance(state, dict) else None
        stages = scene.get("stages") if isinstance(scene, dict) else None
        if isinstance(stages, (list, tuple)):
            return [str(stage) for stage in stages if stage is not None]
    except Exception:
        pass
    return []


def _read_form(elements: dict[str, R.FakeElement], form: dict[str, Any]) -> dict[str, Any]:
    kinds = _field_kinds()
    out: dict[str, Any] = {}
    for key in form:
        element = elements.get(key)
        if element is None:
            out[key] = form[key]
        elif kinds.get(key) == "checkbox":
            out[key] = bool(element.checked)
        else:
            out[key] = "" if element.value is None else str(element.value)
    return out


class _MetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.head: str = ""
        self.head_depth: int | None = None
        self.head_parts: list[str] = []
        self.lines: list[dict[str, Any]] = []
        self.line: dict[str, Any] | None = None
        self.line_depth: int | None = None
        self.line_time: list[str] = []
        self.line_text: list[str] = []
        self.in_b = False
        self.chips: list[str] = []
        self.chip: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = (dict(attrs).get("class") or "").split()
        self.stack.append(tag)
        depth = len(self.stack)
        if tag == "span" and "chip" in classes:
            self.chip = []
            return
        if self.chip is not None:
            return
        if tag == "div" and "recap" in classes:
            return
        if self.line is not None:
            if tag == "b":
                self.in_b = True
            return
        if tag == "div" and "shotline" in classes:
            self.line = {"time": "", "text": "", "lock": False}
            self.line_depth = depth
            self.line_time = []
            self.line_text = []
            self.in_b = False
            return
        if tag == "div" and self.head_depth is None and self.head_parts == []:
            self.head_depth = depth
            self.head_parts = []

    def handle_data(self, data: str) -> None:
        if self.chip is not None:
            self.chip.append(data)
            return
        if self.line is not None:
            if self.in_b:
                self.line_time.append(data)
            else:
                self.line_text.append(data)
            return
        if self.head_depth is not None:
            self.head_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "b" and self.line is not None:
            self.in_b = False
        if self.chip is not None and tag == "span":
            text = " ".join("".join(self.chip).split())
            if text:
                self.chips.append(text)
            self.chip = None
        if self.line is not None and self.line_depth == len(self.stack) and tag == "div":
            timing = " ".join("".join(self.line_time).split())
            text = " ".join("".join(self.line_text).split())
            self.line["time"] = timing
            if timing.lower() == "fix ref":
                self.line["lock"] = True
                self.lines.append({"time": timing, "text": text, "lock": True})
            else:
                self.lines.append({"time": timing, "text": text, "lock": False})
            self.line = None
            self.line_depth = None
        elif self.head_depth == len(self.stack) and tag == "div":
            self.head = " ".join("".join(self.head_parts).split())
            self.head_depth = None
            self.head_parts = []
        if self.stack:
            self.stack.pop()


def _parse_meta(inner_html: str) -> dict[str, Any]:
    parser = _MetaParser()
    try:
        parser.feed(inner_html or "")
        parser.close()
    except Exception:
        return {"head": "", "lines": [], "lock": False, "chips": [], "hasRecap": False}
    lines = parser.lines
    return {
        "head": parser.head,
        "lines": lines,
        "lock": any(line.get("lock") for line in lines),
        "chips": parser.chips,
        "hasRecap": bool(parser.head or lines),
    }


def _normalize_quick_kind(value: Any) -> Any:
    if isinstance(value, str):
        parts = [part.strip() for part in value.split("+") if part.strip()]
        if len(parts) == 1 and parts[0] in QUICK_KINDS:
            return parts[0]
        if parts and all(part in QUICK_KINDS for part in parts):
            return R._arr(parts)
        raise ValueError("Неизвестный быстрый этап.")
    if isinstance(value, (list, tuple)):
        parts = [str(part) for part in value]
        if not parts or any(part not in QUICK_KINDS for part in parts):
            raise ValueError("Неизвестный быстрый этап.")
        return R._arr(parts)
    raise ValueError("Для быстрого действия не указан этап.")


def _run_action(action: str, params: dict[str, Any], elements: dict[str, R.FakeElement]) -> None:
    if action == "new_scene":
        E.newScene()
    elif action == "ref_random":
        E.refRandom()
    elif action == "full_random":
        E.fullRandom()
    elif action == "quick":
        E.quick(_normalize_quick_kind(params.get("kind")))
    elif action == "seq_keep":
        E.seqKeep()
    elif action == "reroll_cam":
        E.rerollCam()
    elif action == "reroll_act":
        E.rerollAct()
    elif action == "reroll_fin":
        E.rerollFin()
    elif action == "reroll_aud":
        E.rerollAud()
    elif action == "fix_coherence":
        E.fixCoherence()
    elif action == "fix_reference":
        E.fixReference()
    elif action == "refresh":
        if E.S["cfg"] is not None:
            E.syncBypassCfg(E.S["cfg"])
        if E.S["scene"] is not None:
            E.renderAll()
    elif action == "toggle_force":
        force_id = str(params.get("forceId") or params.get("force_id") or "")
        use_id = str(params.get("useId") or params.get("use_id") or "")
        if not force_id.startswith("force") or force_id not in elements:
            raise ValueError("Неизвестный переключатель принудительного этапа.")
        if use_id and (use_id not in elements or not use_id.startswith("use")):
            raise ValueError("Неизвестный этап для принудительного переключения.")
        box = elements[force_id]
        if box.kind != "checkbox":
            raise ValueError("Цель принудительного переключения не является флажком.")
        box.checked = not box.checked
        if box.checked and use_id:
            use_box = elements[use_id]
            if use_box.kind == "checkbox":
                use_box.checked = True
        E.newScene()
    else:
        raise ValueError("Неизвестное действие.")


def handle_action(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Тело запроса должно быть JSON-объектом.")
    action = str(payload.get("action") or "").strip()
    if action not in _ACTIONS:
        raise ValueError("Неизвестное действие Scene Studio.")
    params = payload.get("params") if isinstance(payload.get("params"), dict) else {}
    schema = load_schema()
    default_out = str((schema.get("texts") or {}).get("defaultOut") or "Hit New scene.")

    with _engine_lock:
        if action == "reset_defaults":
            form = default_form()
            doc, elements, out_el, meta_el = _build_document(form)
            state = _fresh_state()
            _install_engine(doc, elements, out_el, meta_el, state)
            out_el.value = default_out
            meta_el.innerHTML = ""
            return {
                "ok": True,
                "prompt": default_out,
                "meta": _parse_meta(""),
                "state": _encode_state(state),
                "form": _read_form(elements, form),
                "hasScene": False,
                "stages": [],
                "error": None,
            }

        form = _coerce_form(payload.get("form"))
        doc, elements, out_el, meta_el = _build_document(form)
        restored = _decode_state(payload.get("state"))
        state = restored if isinstance(restored, (dict, list)) and isinstance(restored, dict) and ("scene" in restored or "cfg" in restored or "shots" in restored) else _fresh_state()
        _install_engine(doc, elements, out_el, meta_el, state)
        try:
            _run_action(action, params, elements)
        except ValueError:
            raise
        except Exception as exc:
            raise SceneStudioEngineError(str(exc)) from exc

        prompt = default_out if out_el.value is None else str(out_el.value)
        error = prompt if prompt.startswith("Generate error:") else None
        return {
            "ok": True,
            "prompt": prompt,
            "meta": _parse_meta(meta_el.innerHTML),
            "state": _encode_state(E.S),
            "form": _read_form(elements, form),
            "hasScene": bool(E.S["scene"]),
            "stages": _scene_stages(E.S),
            "error": error,
        }


def _install_engine(doc: R.FakeDocument, elements: dict[str, R.FakeElement], out_el: R.FakeElement, meta_el: R.FakeElement, state: Any) -> None:
    storage = R.FakeStorage()
    R.console.errors = []
    E.document = doc
    E.out = out_el
    E.meta = meta_el
    E.cast = elements.get("cast") or R.FakeElement("cast")
    E.customN = elements.get("customN") or R.FakeElement("customN", value="2")
    E.localStorage = storage
    E.S = state


def _coerce_refs(raw: Any) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, (list, tuple)):
        raise ValueError("Поле refs должно быть списком путей к изображениям.")
    result: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            raise ValueError("Пути референсов должны быть строками.")
        path = item.strip()
        if not path:
            continue
        if len(path) > MAX_REF_PATH_CHARS:
            raise ValueError("Слишком длинный путь референса.")
        if path not in result:
            result.append(path)
    if len(result) > MAX_REFS:
        raise ValueError(f"Можно сохранить не более {MAX_REFS} референсов.")
    return result


def _coerce_start_image(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, dict):
        raw = raw.get("path")
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValueError("Поле startImage должно быть строкой пути к изображению.")
    path = raw.strip()
    if len(path) > MAX_REF_PATH_CHARS:
        raise ValueError("Слишком длинный путь startImage.")
    return path


def _coerce_pose_subject(raw: Any) -> str:
    if raw is None or raw == "":
        return ""
    if not isinstance(raw, str):
        raise ValueError("Поле pose.subject должно быть строкой.")
    text = raw.strip()
    if not text:
        return ""
    if len(text) > MAX_POSE_SUBJECT_CHARS or not POSE_SUBJECT_PATTERN.match(text):
        raise ValueError("Поле pose.subject должно иметь вид <Subject N> или <Picture N>.")
    return text


def _coerce_pose(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("Поле pose должно быть JSON-объектом.")
    record = raw.get("record")
    if not isinstance(record, dict):
        raise ValueError("Поле pose.record должно быть JSON-объектом.")
    try:
        encoded_record = json.dumps(record, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Поле pose.record должно быть сериализуемым JSON.") from exc
    if len(encoded_record) > MAX_POSE_JSON_CHARS:
        raise ValueError("Слишком большой объект pose.record.")
    rendered = record.get("rendered") if isinstance(record.get("rendered"), dict) else {}
    path = str(raw.get("path") or rendered.get("path") or "").strip()
    if not path:
        raise ValueError("Поле pose.path обязательно.")
    if len(path) > MAX_REF_PATH_CHARS:
        raise ValueError("Слишком длинный путь pose.path.")
    media_id = raw.get("mediaId", rendered.get("mediaId"))
    if media_id is not None:
        media_id = str(media_id)[:128]
    name = str(raw.get("name") or "")[:MAX_POSE_NAME_CHARS]
    subject = _coerce_pose_subject(raw.get("subject"))
    item = {
        "modelType": str(raw.get("modelType") or "")[:128],
        "targetKey": str(raw.get("targetKey") or record.get("targetKey") or "")[:128],
        "applyMode": str(raw.get("applyMode") or record.get("applyMode") or "")[:128],
        "mapKind": str(raw.get("mapKind") or record.get("mapKind") or "")[:64],
        "path": path,
        "mediaId": media_id,
        "name": name,
        "record": record,
    }
    if subject:
        item["subject"] = subject
    for field, limit in (("promptHint", 1000), ("camera", 256)):
        value = raw.get(field)
        if isinstance(value, str) and value.strip():
            item[field] = value.strip()[:limit]
    return item


def _coerce_extra_poses(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("Поле extraPoses должно быть массивом.")
    if len(raw) > MAX_EXTRA_POSES:
        raise ValueError(f"Можно сохранить не более {MAX_EXTRA_POSES} дополнительных поз.")
    result: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    for entry in raw:
        pose = _coerce_pose(entry)
        if pose is None:
            continue
        if pose["path"] in seen_paths:
            continue
        seen_paths.add(pose["path"])
        result.append(pose)
    return result


def _saves_path(rt: Any) -> Path:
    return Path(rt.history.state_dir()) / "scene_studio_saves.json"


def _attach_scene_meta(item: dict, source: dict, *, strict: bool) -> None:
    meta = source.get("sceneMeta")
    if meta is None:
        return
    try:
        if not isinstance(meta, dict) or meta.get("version") != 2:
            raise ValueError
        clean = {"version": 2}
        for key, limit in (("poses", 4), ("references", 9)):
            rows = meta.get(key)
            if not isinstance(rows, list) or len(rows) > limit:
                raise ValueError
            ids = set()
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("enabled"), bool):
                    raise ValueError
                for field in ("id", "path", "stageId", "subject", "source"):
                    if field in row or field in ("id", "path"):
                        if not isinstance(row.get(field), str) or not 0 < len(row[field]) <= 1024:
                            raise ValueError
                if row["id"] in ids:
                    raise ValueError
                ids.add(row["id"])
                roles = row.get("roles", [])
                if not isinstance(roles, list) or len(roles) > 32 or any(
                    not isinstance(role, str) or len(role) > 80 for role in roles
                ):
                    raise ValueError
            clean[key] = [{k: v for k, v in row.items() if k in (
                "id", "path", "enabled", "stageId", "subject", "source", "roles"
            )} for row in rows]
        if "names" in meta:
            names = meta["names"]
            if not isinstance(names, dict) or len(names) > 32 or any(
                not k.startswith("sec") or len(k) > 64 or not isinstance(v, str) or len(v) > 70
                for k, v in names.items()
            ):
                raise ValueError
            clean["names"] = names
        item["sceneMeta"] = clean
    except ValueError:
        if strict:
            raise ValueError("Invalid Scene Studio metadata v2") from None


def _read_saves(path: Path) -> list[dict[str, Any]]:
    try:
        with path.open(encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    items: list[dict[str, Any]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        text = entry.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        item_id = entry.get("id")
        if not isinstance(item_id, str) or not item_id:
            item_id = str(int(time.time() * 1000))
        try:
            refs = _coerce_refs(entry.get("refs"))
        except ValueError:
            refs = []
        try:
            start_image = _coerce_start_image(entry.get("startImage"))
        except ValueError:
            start_image = ""
        try:
            pose = _coerce_pose(entry.get("pose"))
        except ValueError:
            pose = None
        try:
            extra_poses = _coerce_extra_poses(entry.get("extraPoses"))
        except ValueError:
            extra_poses = []
        item = {
            "id": item_id,
            "at": str(entry.get("at") or ""),
            "label": str(entry.get("label") or "промпт")[:MAX_LABEL_CHARS],
            "text": text,
            "refs": refs,
        }
        if start_image:
            item["startImage"] = start_image
        if pose is not None:
            item["pose"] = pose
        if extra_poses:
            item["extraPoses"] = extra_poses
        _attach_scene_meta(item, entry, strict=False)
        items.append(item)
    return items[:MAX_SAVES]


def _write_saves(path: Path, items: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(items[:MAX_SAVES], handle, ensure_ascii=False, indent=2)
    os.replace(temp, path)


def list_saves(rt: Any) -> list[dict[str, Any]]:
    with _saves_lock:
        return _read_saves(_saves_path(rt))


def add_save(rt: Any, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Данные сохранения должны быть JSON-объектом.")
    text = payload.get("text")
    if not isinstance(text, str):
        raise ValueError("Не передан текст промпта.")
    if not text.strip() or text.strip() == "Hit New scene.":
        raise ValueError("Сначала сгенерируйте сцену, затем сохраняйте промпт.")
    if len(text) > MAX_PROMPT_CHARS:
        raise ValueError("Промпт слишком большой для сохранения.")
    label = payload.get("label")
    refs = _coerce_refs(payload.get("refs"))
    start_image = _coerce_start_image(payload.get("startImage"))
    pose = _coerce_pose(payload.get("pose"))
    extra_poses = _coerce_extra_poses(payload.get("extraPoses"))
    if not isinstance(label, str) or not label.strip():
        stages = payload.get("stages")
        stage_text = "+".join(str(part) for part in stages) if isinstance(stages, (list, tuple)) and stages else "сцена"
        label = f"{stage_text} · {' '.join(text[:48].split())}"
    label = label.replace("<", "").replace(">", "").strip()[:MAX_LABEL_CHARS] or "промпт"
    now = datetime.now()
    with _saves_lock:
        path = _saves_path(rt)
        items = _read_saves(path)
        identifier = str(int(time.time() * 1000))
        while any(item["id"] == identifier for item in items):
            identifier = str(int(identifier) + 1)
        item = {
            "id": identifier,
            "at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "label": label,
            "text": text,
            "refs": refs,
        }
        if start_image:
            item["startImage"] = start_image
        if pose is not None:
            item["pose"] = pose
        if extra_poses:
            item["extraPoses"] = extra_poses
        _attach_scene_meta(item, payload, strict=True)
        items.insert(0, item)
        items = items[:MAX_SAVES]
        _write_saves(path, items)
        return {"item": item, "saves": items}


def delete_save(rt: Any, save_id: str) -> list[dict[str, Any]]:
    wanted = str(save_id)
    with _saves_lock:
        path = _saves_path(rt)
        items = [item for item in _read_saves(path) if item["id"] != wanted]
        _write_saves(path, items)
        return items


def clear_saves(rt: Any) -> list[dict[str, Any]]:
    with _saves_lock:
        _write_saves(_saves_path(rt), [])
        return []


def _history_path(rt: Any) -> Path:
    return Path(rt.history.state_dir()) / "scene_studio_history.json"


def _coerce_history_result(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("Поле result должно быть JSON-объектом.")
    job_id = raw.get("jobId")
    path = raw.get("path")
    if not isinstance(job_id, str) or not job_id.strip():
        raise ValueError("Поле result.jobId обязательно.")
    if not isinstance(path, str) or not path.strip():
        raise ValueError("Поле result.path обязательно.")
    if len(path) > MAX_REF_PATH_CHARS:
        raise ValueError("Слишком длинный путь result.path.")
    kind = raw.get("kind")
    at = raw.get("at")
    return {
        "jobId": job_id.strip()[:128],
        "modelType": str(raw.get("modelType") or "")[:128],
        "modelName": str(raw.get("modelName") or "")[:240],
        "kind": "image" if kind == "image" else "video",
        "path": path.strip(),
        "at": int(at) if isinstance(at, (int, float)) and not isinstance(at, bool) and at > 0 else int(time.time() * 1000),
    }


def _history_key(item: dict[str, Any]) -> str:
    return json.dumps(
        [
            item.get("form"),
            item.get("text"),
            item.get("refs"),
            item.get("startImage") or "",
            item.get("pose"),
            item.get("extraPoses"),
            item.get("sceneMeta"),
            item.get("result"),
        ],
        ensure_ascii=False,
        sort_keys=True,
    )


def _read_history(path: Path) -> list[dict[str, Any]]:
    try:
        with path.open(encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        text = entry.get("text")
        if not isinstance(text, str):
            continue
        item_id = entry.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            item_id = f"hist-{int(time.time() * 1000)}"
        item_id = item_id.strip()[:128]
        if item_id in seen_ids:
            continue
        seen_ids.add(item_id)
        try:
            refs = _coerce_refs(entry.get("refs"))
        except ValueError:
            refs = []
        try:
            start_image = _coerce_start_image(entry.get("startImage"))
        except ValueError:
            start_image = ""
        try:
            pose = _coerce_pose(entry.get("pose"))
        except ValueError:
            pose = None
        try:
            extra_poses = _coerce_extra_poses(entry.get("extraPoses"))
        except ValueError:
            extra_poses = []
        try:
            result = _coerce_history_result(entry.get("result"))
        except ValueError:
            result = None
        at = entry.get("at")
        item: dict[str, Any] = {
            "id": item_id,
            "at": int(at) if isinstance(at, (int, float)) and not isinstance(at, bool) and at > 0 else int(time.time() * 1000),
            "label": str(entry.get("label") or "сцена").replace("<", "").replace(">", "").strip()[:MAX_LABEL_CHARS] or "сцена",
            "form": _coerce_form(entry.get("form")),
            "text": text[:MAX_PROMPT_CHARS],
            "refs": refs,
            "result": result,
        }
        if start_image:
            item["startImage"] = start_image
        if pose is not None:
            item["pose"] = pose
        if extra_poses:
            item["extraPoses"] = extra_poses
        _attach_scene_meta(item, entry, strict=False)
        items.append(item)
        if len(items) >= MAX_HISTORY:
            break
    return items


def _write_history(path: Path, items: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(items[:MAX_HISTORY], handle, ensure_ascii=False, indent=2)
    os.replace(temp, path)


def list_history(rt: Any) -> list[dict[str, Any]]:
    with _history_lock:
        return _read_history(_history_path(rt))


def add_history_entry(rt: Any, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Данные истории должны быть JSON-объектом.")
    text = payload.get("text")
    if not isinstance(text, str):
        raise ValueError("Не передан текст промпта.")
    if len(text) > MAX_PROMPT_CHARS:
        raise ValueError("Промпт слишком большой для истории.")
    label = payload.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("Не передана метка версии.")
    label = label.replace("<", "").replace(">", "").strip()[:MAX_LABEL_CHARS]
    form = _coerce_form(payload.get("form"))
    refs = _coerce_refs(payload.get("refs"))
    start_image = _coerce_start_image(payload.get("startImage"))
    pose = _coerce_pose(payload.get("pose"))
    extra_poses = _coerce_extra_poses(payload.get("extraPoses"))
    result = _coerce_history_result(payload.get("result"))
    at = payload.get("at")
    timestamp = int(at) if isinstance(at, (int, float)) and not isinstance(at, bool) and at > 0 else int(time.time() * 1000)
    item: dict[str, Any] = {
        "id": "",
        "at": timestamp,
        "label": label,
        "form": form,
        "text": text,
        "refs": refs,
        "result": result,
    }
    if start_image:
        item["startImage"] = start_image
    if pose is not None:
        item["pose"] = pose
    if extra_poses:
        item["extraPoses"] = extra_poses
    _attach_scene_meta(item, payload, strict=True)
    with _history_lock:
        path = _history_path(rt)
        items = _read_history(path)
        if items and _history_key(items[0]) == _history_key(item):
            return {"item": items[0], "history": items}
        raw_id = payload.get("id")
        identifier = raw_id.strip()[:128] if isinstance(raw_id, str) and raw_id.strip() else ""
        if not identifier:
            identifier = f"hist-{timestamp}"
        if any(existing["id"] == identifier for existing in items):
            base = identifier
            suffix = 1
            while any(existing["id"] == identifier for existing in items):
                identifier = f"{base}-{suffix}"
                suffix += 1
        item["id"] = identifier
        items.insert(0, item)
        items = items[:MAX_HISTORY]
        _write_history(path, items)
        return {"item": item, "history": items}


def delete_history_entry(rt: Any, entry_id: str) -> list[dict[str, Any]]:
    wanted = str(entry_id)
    with _history_lock:
        path = _history_path(rt)
        items = [item for item in _read_history(path) if item["id"] != wanted]
        _write_history(path, items)
        return items


def clear_history(rt: Any) -> list[dict[str, Any]]:
    with _history_lock:
        _write_history(_history_path(rt), [])
        return []
