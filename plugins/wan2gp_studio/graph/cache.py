# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Step memoization: content hashes of Studio IR nodes and reuse of their completed outputs.

A node's content hash is a pure function of what the node does::

    H(node) = digest(node_type, enabled, normalized_params, upstream_hashes)

``normalized_params`` is the node's params in the form the executor uses them — the WanGP task settings of a
generation node, the canonical processor and parameters of a ``postprocess`` node (``resolve_postprocess``),
the resolved file of an input node — so a legacy ``lanczos2`` and ``lanczos`` x 2 hash alike.
``upstream_hashes`` is ``[(source port, target port, H(source))]`` for every incoming edge, sorted by target
port: ports are keyed by name, but the order of the values reaching one port is meaningful (``ffmpeg_concat``,
variadic ``image_refs``). A placeholder in the params (``{{style}}``, ``$name``) adds the node declaring the
variable to the upstream.

Completed outputs are stored in run state (``node_outputs`` of each run record) and looked up by hash. The hash
alone cannot tell that an upstream node ran again and produced another file (a node with a random seed does so
on every run although its hash never changes), so every output also records a signature of the exact input values
it was produced from — files by path, size and modification time — and an output is reused only when both match.
Nodes that randomize (seed < 0) are never reused on their own; a retry of the run they belong to keeps them.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from typing import Any, Iterable

from . import scope as graph_scope
from .exec_support import AUDIO_EXTS, IMAGE_EXTS, VIDEO_EXTS, input_node_path
from .ir import CONFIG_NODE_TYPES, GENERATION_NODE_TYPES, INPUT_NODE_TYPES, topological_order
from .nodes import build_task_settings, config_settings_for_node
from .processors import LEGACY_PARAMETER_KEYS, METHOD_KEYS, resolve_postprocess

#: Param keys that never change what a node produces.
COSMETIC_PARAM_KEYS = frozenset({"poseCamera", "ui", "ui_state", "cache", "comfyui", "mode", "target_media", "process_id"})
#: Numeric params of the media operations: the cast and the fallback the executor applies to each.
MEDIA_OP_NUMBERS: dict[str, dict[str, tuple[type, int | float]]] = {
    "ffmpeg_trim": {"start": (float, 0), "duration": (float, 0)},
    "ffmpeg_resize": {"width": (int, 1280), "height": (int, 720)},
    "ffmpeg_fps": {"fps": (float, 24)},
}
CACHE_FORMAT = 1
_MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS | AUDIO_EXTS


@dataclass(frozen=True)
class NodeFingerprint:
    content_hash: str
    #: True when the node picks a new random seed on every run.
    volatile: bool


def _canonical(value: Any) -> Any:
    """``value`` as plain JSON data: tuples become lists, integral floats become ints, anything else a string."""
    if isinstance(value, dict):
        return {str(key): _canonical(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_canonical(item) for item in value]
    if isinstance(value, float):
        return int(value) if value.is_integer() and abs(value) < 1e15 else value
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return str(value)


def digest(value: Any) -> str:
    """16 hex characters identifying ``value`` structurally, whatever the order of its dict keys."""
    text = json.dumps(_canonical(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.blake2b(text.encode("utf-8"), digest_size=8).hexdigest()


def file_fingerprint(path: str) -> list[int] | None:
    """``[size, mtime_ns]`` of an existing file, else ``None``."""
    try:
        stat = os.stat(path)
    except (OSError, ValueError):
        return None
    return [stat.st_size, stat.st_mtime_ns]


def _is_file_value(value: str) -> bool:
    if os.path.splitext(value)[1].lower() in _MEDIA_EXTS:
        return True
    return len(value) < 1024 and "\n" not in value and (os.sep in value or "/" in value)


def value_identity(value: Any) -> Any:
    """How ``value`` reaches a node: a file by path, size and modification time, anything else by content."""
    if isinstance(value, str) and _is_file_value(value):
        stat = file_fingerprint(value)
        if stat is not None:
            return ["file", value, stat]
    return _canonical(value)


def input_signature(inputs: dict[str, list[Any]]) -> str:
    """Signature of the values wired into a node (as ``connected_values`` returns them), per port in edge order."""
    return digest({port: [value_identity(value) for value in values] for port, values in sorted(inputs.items())})


def _identified(value: Any) -> Any:
    """``value`` with every file path in it replaced by the file's identity."""
    if isinstance(value, dict):
        return {str(key): _identified(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_identified(item) for item in value]
    return value_identity(value)


def random_seed(seed: Any) -> bool:
    """True when WanGP picks a fresh random seed: a negative one, or one that is not a number."""
    if seed is None or isinstance(seed, bool):
        return False
    if isinstance(seed, (int, float)):
        return seed < 0
    text = str(seed).strip()
    if not text:
        return False
    try:
        number = float(text)
    except ValueError:
        return True
    return number < 0


def _plain(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if key not in COSMETIC_PARAM_KEYS}


def _media_op_params(node_type: str, params: dict[str, Any]) -> dict[str, Any]:
    out = _plain(params)
    if node_type == "extract_frame":
        out.pop("frame_index", None)
        try:
            out["frame"] = int(params.get("frame") or params.get("frame_index") or 1)
        except (TypeError, ValueError):
            pass
    for key, (cast, fallback) in MEDIA_OP_NUMBERS.get(node_type, {}).items():
        try:
            out[key] = cast(params.get(key) or fallback)
        except (TypeError, ValueError):
            pass
    return out


def normalized_params(
    node: dict[str, Any],
    *,
    catalog: Any = None,
    model_defs: dict[str, dict[str, Any]] | None = None,
    host: Any = None,
    runtime_inputs: Any = None,
    graph_settings: dict[str, Any] | None = None,
    audio_connected: bool = False,
) -> tuple[dict[str, Any], bool]:
    """``(normalized params, randomizes)`` of one node, in the terms of the module docstring."""
    node_type = str(node.get("type") or "")
    params = node.get("params") if isinstance(node.get("params"), dict) else {}
    if node_type in INPUT_NODE_TYPES:
        path = input_node_path(node, runtime_inputs)
        return {"path": path, "file": file_fingerprint(path) if path else None}, False
    if node_type in CONFIG_NODE_TYPES:
        return config_settings_for_node(node), False
    if node_type in GENERATION_NODE_TYPES:
        raw_settings = params.get("settings") if isinstance(params.get("settings"), dict) else {}
        model_type = str(params.get("model_type") or raw_settings.get("model_type") or "").strip()
        model_def = None
        if model_type:
            get_def = getattr(host, "get_model_def", None)
            try:
                got = get_def(model_type) if callable(get_def) else None
            except Exception:  # noqa: BLE001 - an unavailable host leaves the node on its own params
                got = None
            model_def = got if isinstance(got, dict) else (model_defs or {}).get(model_type)
        try:
            settings = build_task_settings(
                node, {}, graph_settings or {}, host, model_def=model_def, variables={},
            )
        except Exception:  # noqa: BLE001 - a node that cannot build yet hashes by its raw params
            return _plain(params), False
        # WanGP draws a seed of its own unless the settings carry one, so a generation node without a seed randomizes.
        return {"settings": settings}, settings.get("seed") is None or random_seed(settings.get("seed"))
    if node_type == "postprocess":
        resolved, _problems = resolve_postprocess(params, catalog, audio_connected=audio_connected)
        normalized: dict[str, Any] = {
            "process_type": resolved.process_type,
            "method": resolved.process_id,
            "parameters": resolved.parameters,
        }
        extra = {
            key: value for key, value in params.items()
            if key not in COSMETIC_PARAM_KEYS and key not in METHOD_KEYS and key not in LEGACY_PARAMETER_KEYS
            and key not in ("process_type", "parameters")
        }
        if extra:
            normalized["extra"] = extra  # the file to process when no edge feeds the node, reference files, …
        return normalized, random_seed(resolved.parameters.get("seed"))
    if node_type == "prompt_enhancer":
        try:
            seed = int(params.get("seed") or -1)
        except (TypeError, ValueError):
            seed = -1
        return _plain(params), seed < 0
    return _media_op_params(node_type, params), False


class _DefaultsMemo:
    """Host wrapper answering ``get_default_settings`` once per model; hashing asks for every generation node."""

    def __init__(self, host: Any) -> None:
        self._host = host
        self._defaults: dict[str, dict[str, Any]] = {}

    def __getattr__(self, name: str) -> Any:
        return getattr(self._host, name)

    def get_default_settings(self, model_type: str) -> dict[str, Any]:
        if model_type not in self._defaults:
            self._defaults[model_type] = self._host.get_default_settings(model_type)
        return self._defaults[model_type]


def content_hashes(
    graph: dict[str, Any],
    *,
    catalog: Any = None,
    model_defs: dict[str, dict[str, Any]] | None = None,
    host: Any = None,
    runtime_inputs: Any = None,
) -> dict[str, NodeFingerprint]:
    """Node id -> fingerprint. The graph must be acyclic and its edges reference existing nodes."""
    if host is not None:
        host = _DefaultsMemo(host)
    nodes = graph.get("nodes") or []
    by_id = {str(node["id"]): node for node in nodes}
    incoming = graph_scope.incoming_by_node(graph.get("edges") or [])
    deps = graph_scope.variable_deps(nodes, graph.get("edges") or [])
    graph_settings = graph.get("graph_settings") or {}
    fingerprints: dict[str, NodeFingerprint] = {}
    for node_id in topological_order(graph):
        node = by_id[node_id]
        params, volatile = normalized_params(
            node,
            catalog=catalog,
            model_defs=model_defs,
            host=host,
            runtime_inputs=runtime_inputs,
            graph_settings=graph_settings,
            audio_connected=any(target == "audio" for _, target, _ in incoming.get(node_id, [])),
        )
        upstream = [(source, target, fingerprints[src].content_hash) for source, target, src in incoming.get(node_id, []) if src in fingerprints]
        upstream.extend(
            (f"variable:{name}", f"variable:{name}", fingerprints[producer].content_hash)
            for name, producer in deps.get(node_id, [])
            if producer in fingerprints
        )
        upstream.sort(key=lambda item: item[1])
        fingerprints[node_id] = NodeFingerprint(
            digest({
                "type": node["type"],
                "enabled": bool(node.get("enabled", True)),
                "params": _identified(params),
                "upstream": upstream,
            }),
            volatile,
        )
    return fingerprints


def make_output_entry(
    *,
    node_id: str,
    fingerprint: NodeFingerprint,
    signature: str,
    values: dict[str, Any],
    files: list[str],
    variables: dict[str, Any],
    run_id: str,
) -> dict[str, Any]:
    """The run-state record of one completed node: what it produced and from which inputs."""
    media = [value for value in values.values() if isinstance(value, str) and os.path.splitext(value)[1].lower() in _MEDIA_EXTS]
    stats: dict[str, list[int]] = {}
    for path in dict.fromkeys([*files, *media]):
        stat = file_fingerprint(path)
        if stat is not None:
            stats[path] = stat
    return {
        "format": CACHE_FORMAT,
        "node_id": node_id,
        "content_hash": fingerprint.content_hash,
        "input_signature": signature,
        "volatile": fingerprint.volatile,
        "values": dict(values),
        "files": list(files),
        "fingerprints": stats,
        "variables": dict(variables),
        "run_id": run_id,
        "created_at": time.time(),
    }


def entry_is_usable(entry: Any) -> bool:
    """False when a file the output points at was deleted or rewritten since the output was produced."""
    if not isinstance(entry, dict) or not isinstance(entry.get("values"), dict):
        return False
    stats = entry.get("fingerprints") or {}
    if any(file_fingerprint(path) != expected for path, expected in stats.items()):
        return False
    return all(path in stats or file_fingerprint(path) is not None for path in entry.get("files") or [])


def restore_variables(variables: dict[str, Any], entry: dict[str, Any], node_id: str) -> None:
    """Re-declare the variables a reused node produced, under the id the node has in this graph."""
    source_id = str(entry.get("node_id") or node_id)
    for name, value in (entry.get("variables") or {}).items():
        if name == f"{source_id}.text":
            variables[f"{node_id}.text"] = value
        elif name == f"{source_id}.output":
            variables[f"{node_id}.output"] = value
        else:
            variables[name] = value


def cache_index(runs: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Content hash -> newest completed output of a deterministic node among ``runs``."""
    index: dict[str, dict[str, Any]] = {}
    for run in sorted(runs, key=lambda run: float(run.get("created_at") or 0), reverse=True):
        for entry in (run.get("node_outputs") or {}).values():
            if isinstance(entry, dict) and not entry.get("volatile"):
                index.setdefault(str(entry.get("content_hash")), entry)
    return index


class OutputReuse:
    """Read side of the cache for one run: the outputs its nodes may take instead of running."""

    def __init__(
        self,
        index: dict[str, dict[str, Any]] | None = None,
        *,
        base: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self._index = index or {}
        #: Node id -> output in the run a retry continues; kept whatever its seed.
        self._base = base or {}

    def find(self, node_id: str, fingerprint: NodeFingerprint, signature: str) -> dict[str, Any] | None:
        """The output of an earlier run that is exactly what this node would produce now, if there is one."""
        entry = self._base.get(node_id)
        if entry is not None and self._matches(entry, fingerprint, signature):
            return entry
        if fingerprint.volatile:
            return None
        entry = self._index.get(fingerprint.content_hash)
        return entry if entry is not None and self._matches(entry, fingerprint, signature) else None

    @staticmethod
    def _matches(entry: dict[str, Any], fingerprint: NodeFingerprint, signature: str) -> bool:
        return (
            entry.get("content_hash") == fingerprint.content_hash
            and entry.get("input_signature") == signature
            and entry_is_usable(entry)
        )


def reuse_plan(
    graph: dict[str, Any],
    fingerprints: dict[str, NodeFingerprint],
    index: dict[str, dict[str, Any]],
) -> dict[str, bool]:
    """Node id -> whether a run with reuse on would take the node's output from the cache instead of running it.

    A node is reused only when every node it depends on is reused too: a node that runs again may feed it
    another file, and the output on record was produced from the earlier one.
    """
    nodes = graph.get("nodes") or []
    upstream = graph_scope.upstream_ids(nodes, graph.get("edges") or [])
    plan: dict[str, bool] = {}
    for node in nodes:
        node_id = str(node["id"])
        if not node.get("enabled", True):
            plan[node_id] = True  # a disabled node always yields nothing
    for node_id in topological_order(graph):
        if node_id in plan:
            continue
        fingerprint = fingerprints.get(node_id)
        entry = index.get(fingerprint.content_hash) if fingerprint is not None and not fingerprint.volatile else None
        plan[node_id] = (
            entry is not None
            and entry_is_usable(entry)
            and all(plan.get(dep, False) for dep in upstream[node_id])
        )
    return plan
