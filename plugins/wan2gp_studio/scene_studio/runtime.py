# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""JavaScript-compatible runtime helpers and fake DOM for the native Scene Studio engine."""
from __future__ import annotations

import math
import random
import re
from typing import Any


class AttrDict(dict):
    """JS-like object: missing properties read as ``undefined`` and objects are always truthy."""

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int) and not dict.__contains__(self, key):
            return dict.get(self, str(key))
        return dict.get(self, key)

    def __getattr__(self, key: str) -> Any:
        if key.startswith("__") and key.endswith("__"):
            raise AttributeError(key)
        return dict.get(self, key)

    def __setattr__(self, key: str, value: Any) -> None:
        if key.startswith("__") and key.endswith("__"):
            object.__setattr__(self, key, value)
        else:
            self[key] = value

    def __bool__(self) -> bool:
        return True


class JSArray(list):
    """JS array: always truthy, even when empty."""

    def __bool__(self) -> bool:
        return True


def _wrap(value: Any) -> Any:
    if isinstance(value, (AttrDict, JSArray)):
        return value
    if isinstance(value, dict):
        return AttrDict({key: _wrap(item) for key, item in value.items()})
    if isinstance(value, list):
        return JSArray([_wrap(item) for item in value])
    return value


def _plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items() if not callable(item)}
    if isinstance(value, list):
        return [_plain(item) for item in value if not callable(item)]
    if callable(value):
        return None
    return value


def _obj(value: dict | None = None) -> AttrDict:
    return AttrDict(value or {})


def _arr(value: list | None = None) -> JSArray:
    return JSArray(value or [])


def _spread(value: Any) -> dict:
    if isinstance(value, dict):
        return dict(value)
    return {}


def _get(obj: Any, key: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        if dict.__contains__(obj, key):
            return dict.__getitem__(obj, key)
        if isinstance(key, (int, float)) and not isinstance(key, bool):
            skey = str(int(key)) if float(key).is_integer() else str(key)
            return dict.get(obj, skey)
        return None
    if isinstance(obj, (list, tuple, str)):
        if key == "length":
            return len(obj)
        if isinstance(key, bool):
            return None
        if isinstance(key, (int, float)):
            idx = int(key)
            if 0 <= idx < len(obj):
                return obj[idx]
            return None
        if isinstance(key, str):
            if key.isdigit():
                idx = int(key)
                if 0 <= idx < len(obj):
                    return obj[idx]
            if key == "length":
                return len(obj)
        return None
    if key == "length":
        try:
            return len(obj)
        except TypeError:
            return None
    try:
        return getattr(obj, str(key), None)
    except Exception:
        return None


def _set(obj: Any, key: Any, value: Any) -> Any:
    if isinstance(obj, dict):
        obj[key] = value
        return value
    if isinstance(obj, list):
        try:
            idx = int(key)
            if 0 <= idx < len(obj):
                obj[idx] = value
                return value
        except (TypeError, ValueError):
            pass
        obj.append(value)
        return value
    setattr(obj, str(key), value)
    return value


def _len(value: Any) -> int:
    if value is None:
        return 0
    try:
        return len(value)
    except TypeError:
        return 0


def _add(a: Any, b: Any) -> Any:
    if isinstance(a, str) or isinstance(b, str):
        return _str(a) + _str(b)
    if isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
        return a + b
    if isinstance(a, bool) or isinstance(b, bool):
        return _num(a) + _num(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + b
    return _num(a) + _num(b)


def _eq(a: Any, b: Any) -> bool:
    if isinstance(a, (dict, list)) or isinstance(b, (dict, list)):
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return type(a) is type(b) and a == b


def _neq(a: Any, b: Any) -> bool:
    return not _eq(a, b)


def _str(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        if value == 0:
            return "0"
        if value.is_integer():
            return str(int(value))
        return repr(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (list, tuple)):
        return ",".join("" if item is None else _str(item) for item in value)
    return str(value)


def _num(value: Any) -> int | float:
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)):
        return value
    if value is None:
        return float("nan")
    text = str(value).strip()
    if not text:
        return 0
    try:
        if re.fullmatch(r"[+-]?\d+", text):
            return int(text)
        return float(text)
    except ValueError:
        return float("nan")


def _bool(value: Any) -> bool:
    return bool(value)


def _is_nan(value: Any) -> bool:
    try:
        number = _num(value)
        return isinstance(number, float) and math.isnan(number)
    except Exception:
        return True


def _typeof(value: Any) -> str:
    if value is None:
        return "undefined"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if callable(value):
        return "function"
    return "object"


def _tmpl(parts: list[Any]) -> str:
    return "".join(_str(part) for part in parts)


def _floor(value: Any) -> int:
    number = _num(value)
    if isinstance(number, float) and (math.isnan(number) or math.isinf(number)):
        return number
    return math.floor(number)


def _round(value: Any) -> int:
    number = _num(value)
    if isinstance(number, float) and (math.isnan(number) or math.isinf(number)):
        return number
    return math.floor(number + 0.5)


def _max(*values: Any) -> Any:
    nums = [_num(v) for v in values]
    if not nums:
        return float("-inf")
    for n in nums:
        if isinstance(n, float) and math.isnan(n):
            return float("nan")
    return max(nums)


def _min(*values: Any) -> Any:
    nums = [_num(v) for v in values]
    if not nums:
        return float("inf")
    for n in nums:
        if isinstance(n, float) and math.isnan(n):
            return float("nan")
    return min(nums)


def _abs(value: Any) -> Any:
    return abs(_num(value))


_RNG = random.Random()


def seed_rng(seed: Any) -> None:
    _RNG.seed(seed)


def _random() -> float:
    return _RNG.random()


def _keys(value: Any) -> JSArray:
    if isinstance(value, dict):
        return JSArray(list(value.keys()))
    return JSArray([])


def _values(value: Any) -> JSArray:
    if isinstance(value, dict):
        return JSArray(list(value.values()))
    return JSArray([])


def _is_array(value: Any) -> bool:
    return isinstance(value, list)


def _push(items: Any, *values: Any) -> int:
    if isinstance(items, list):
        for value in values:
            items.append(value)
        return len(items)
    return 0


def _join(items: Any, separator: Any = ",") -> str:
    if items is None:
        return ""
    if isinstance(items, str):
        return items
    sep = "," if separator is None else _str(separator)
    try:
        return sep.join("" if item is None else _str(item) for item in items)
    except TypeError:
        return _str(items)


def _slice(value: Any, start: Any = None, end: Any = None) -> Any:
    if value is None:
        return None
    length = len(value)
    if start is None:
        a = 0
    else:
        a = int(_num(start))
        if a < 0:
            a = max(length + a, 0)
    if end is None:
        b = length
    else:
        b = int(_num(end))
        if b < 0:
            b = max(length + b, 0)
    if isinstance(value, str):
        return value[a:b]
    result = list(value[a:b])
    return JSArray(result)


class _RegExp:
    def __init__(self, pattern: str, flags: str = "") -> None:
        self.pattern = pattern
        self.flags = flags or ""
        py_flags = 0
        if "i" in self.flags:
            py_flags |= re.IGNORECASE
        if "m" in self.flags:
            py_flags |= re.MULTILINE
        if "s" in self.flags:
            py_flags |= re.DOTALL
        self.rx = re.compile(pattern, py_flags)


def _R(pattern: str, flags: str = "") -> _RegExp:
    return _RegExp(pattern, flags)


def _test(regex: Any, value: Any) -> bool:
    if not isinstance(regex, _RegExp):
        return False
    return regex.rx.search(_str(value)) is not None


def _match(value: Any, regex: Any) -> JSArray | None:
    text = _str(value)
    if not isinstance(regex, _RegExp):
        return None
    if "g" in regex.flags:
        found = [m.group(0) for m in regex.rx.finditer(text)]
        return JSArray(found) if found else None
    m = regex.rx.search(text)
    if m is None:
        return None
    return JSArray([m.group(0), *m.groups()])


def _replace(value: Any, old: Any, new: Any) -> str:
    text = _str(value)
    replacement = _str(new)
    if isinstance(old, _RegExp):
        count = 0 if "g" in old.flags else 1
        return old.rx.sub(lambda _m: replacement, text, count=count)
    old_text = _str(old)
    return text.replace(old_text, replacement, 1)


def _pad_start(value: Any, target: Any, pad: Any = " ") -> str:
    text = _str(value)
    wanted = int(_num(target))
    if len(text) >= wanted:
        return text
    pad_text = _str(pad) if pad is not None else " "
    if not pad_text:
        return text
    need = wanted - len(text)
    prefix = (pad_text * ((need // len(pad_text)) + 1))[:need]
    return prefix + text


def _trim(value: Any) -> str:
    return _str(value).strip()


def _lower(value: Any) -> str:
    return _str(value).lower()


def _upper(value: Any) -> str:
    return _str(value).upper()


def _includes(value: Any, needle: Any) -> bool:
    if isinstance(value, str):
        return _str(needle) in value
    if isinstance(value, (list, tuple)):
        return any(_eq(item, needle) for item in value)
    return False


def _concat(value: Any, other: Any) -> JSArray:
    result = list(value) if isinstance(value, (list, tuple)) else [value]
    if isinstance(other, (list, tuple)):
        result.extend(other)
    else:
        result.append(other)
    return JSArray(result)


def _split(value: Any, separator: Any = None) -> JSArray:
    text = _str(value)
    if separator is None:
        return JSArray([text])
    sep = _str(separator)
    if sep == "":
        return JSArray(list(text))
    return JSArray(text.split(sep))


def _map(seq: Any, callback: Any) -> JSArray:
    if seq is None:
        return JSArray([])
    return JSArray([callback(item, index) for index, item in enumerate(seq)])


def _call_with_item_index(callback: Any, item: Any, index: int) -> Any:
    try:
        nargs = callback.__code__.co_argcount
    except AttributeError:
        nargs = 2
    if nargs == 0:
        return callback()
    if nargs == 1:
        return callback(item)
    return callback(item, index)


def _for_each(seq: Any, callback: Any) -> None:
    if seq is None or callback is None:
        return None
    for index, item in enumerate(seq):
        _call_with_item_index(callback, item, index)
    return None


def _first(generator: Any) -> Any:
    for item in generator:
        return item
    return None


class _Set:
    def __init__(self, *values: Any) -> None:
        self._items: list[Any] = []
        for value in values:
            self.add(value)

    def add(self, value: Any) -> "_Set":
        if not any(_eq(existing, value) for existing in self._items):
            self._items.append(value)
        return self

    def has(self, value: Any) -> bool:
        return any(_eq(existing, value) for existing in self._items)


def _set_add(target: Any, value: Any) -> Any:
    if hasattr(target, "add"):
        return target.add(value)
    return target


def _set_has(target: Any, value: Any) -> bool:
    if hasattr(target, "has"):
        return bool(target.has(value))
    return False


def _enumerate(seq: Any):
    if seq is None:
        return enumerate([])
    return enumerate(seq)


def _range(start: Any, end: Any):
    return range(int(_num(start)), int(_num(end)))


def speak() -> AttrDict:
    seen: list[str] = []

    def first(person: Any) -> str:
        return person["name"] if person is not None and _get(person, "name") else "the person"

    def is_used(person: Any) -> bool:
        if person is None:
            return False
        name = _get(person, "name")
        return bool(name) and name in seen

    def take(person: Any) -> None:
        if person is not None and _get(person, "name"):
            if person["name"] not in seen:
                seen.append(person["name"])

    def js_s(person: Any) -> str:
        if person is None:
            return "they"
        if not is_used(person):
            take(person)
            return first(person)
        pr = _get(person, "pr")
        return "she" if pr == "she" else "he" if pr == "he" else "they"

    def js_o(person: Any) -> str:
        if person is None:
            return "them"
        if not is_used(person):
            take(person)
            return first(person)
        pr = _get(person, "pr")
        return "her" if pr == "she" else "him" if pr == "he" else "them"

    def js_p(person: Any) -> str:
        if person is None:
            return "their"
        if not is_used(person):
            take(person)
            return first(person) + "'s"
        pr = _get(person, "pr")
        return "her" if pr == "she" else "his" if pr == "he" else "their"

    def js_self(person: Any) -> str:
        if person is None:
            return "themselves"
        pr = _get(person, "pr")
        return "herself" if pr == "she" else "himself" if pr == "he" else "themselves"

    return _obj({"s": js_s, "o": js_o, "p": js_p, "self": js_self})


def toggleCustom() -> None:
    return None


def paintSections() -> None:
    return None


class _Console:
    def __init__(self) -> None:
        self.errors: list[Any] = []

    def error(self, *args: Any) -> None:
        self.errors.append(args)


class _ClassList:
    def add(self, *_args: Any) -> None:
        return None

    def remove(self, *_args: Any) -> None:
        return None

    def toggle(self, *_args: Any) -> None:
        return None

    def contains(self, *_args: Any) -> bool:
        return False


class FakeElement:
    def __init__(self, element_id: str = "", value: Any = "", checked: bool = False, kind: str = "text") -> None:
        self.id = element_id
        self.value = value
        self.checked = bool(checked)
        self.defaultChecked = bool(checked)
        self.defaultValue = value
        self.innerHTML = ""
        self.textContent = ""
        self.className = ""
        self.style: dict[str, Any] = {}
        self.options: list[Any] = []
        self.classList = _ClassList()
        self.kind = kind
        self.attributes: dict[str, str] = {"id": element_id}
        self.onclick = None

    def insertAdjacentHTML(self, _where: str, html: str) -> None:
        self.innerHTML += str(html)

    def appendChild(self, _child: Any) -> None:
        return None

    def addEventListener(self, *_args: Any) -> None:
        return None

    def querySelectorAll(self, *_args: Any) -> list[Any]:
        return []

    def querySelector(self, *_args: Any) -> Any:
        return None

    def closest(self, *_args: Any) -> Any:
        return None

    def getAttribute(self, name: str) -> Any:
        return self.attributes.get(name)

    def preventDefault(self) -> None:
        return None


class FakeStorage:
    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def getItem(self, key: str) -> Any:
        return self._data.get(str(key))

    def setItem(self, key: str, value: Any) -> None:
        self._data[str(key)] = _str(value)

    def removeItem(self, key: str) -> None:
        self._data.pop(str(key), None)


class FakeDocument:
    def __init__(self, elements: dict[str, FakeElement] | None = None) -> None:
        self.elements = elements or {}
        self.body = FakeElement("body")
        self.storage = FakeStorage()
        self.localStorage = self.storage

    def getElementById(self, element_id: Any) -> Any:
        return self.elements.get(str(element_id))

    def createElement(self, tag: str) -> FakeElement:
        return FakeElement("", kind=tag)

    def addEventListener(self, *_args: Any) -> None:
        return None

    def querySelectorAll(self, *_args: Any) -> list[Any]:
        return []

    def querySelector(self, *_args: Any) -> Any:
        return None


console = _Console()
document: FakeDocument | None = None
localStorage: FakeStorage | None = None
out: FakeElement | None = None
meta: FakeElement | None = None
cast: FakeElement | None = None
customN: FakeElement | None = None


__all__ = [
    "AttrDict", "JSArray", "FakeDocument", "FakeElement", "FakeStorage",
    "_RegExp", "_R", "_Set",
    "_abs", "_add", "_arr", "_bool", "_concat", "_enumerate", "_eq", "_first",
    "_floor", "_for_each", "_get", "_includes", "_is_array", "_is_nan", "_join", "_keys",
    "_len", "_lower", "_map", "_match", "_max", "_min", "_neq", "_num", "_obj",
    "_pad_start", "_plain", "_push", "_random", "_range", "_replace", "_round",
    "_set", "_set_add", "_set_has", "_slice", "_spread", "_split", "_str",
    "_test", "_tmpl", "_trim", "_typeof", "_upper", "_values", "_wrap",
    "cast", "console", "customN", "document", "localStorage", "meta", "out",
    "paintSections", "seed_rng", "speak", "toggleCustom",
]
