"""Studio native graph Intermediate Representation (IR), ports and validation.

Own format: ``schema = "wan2gp-studio-graph"``, ``version = 1``.
No imports from ``wan2gp-wanflow-ui`` — this module works with the fork absent.
"""
from __future__ import annotations

import copy
import uuid
from typing import Any

SCHEMA = "wan2gp-studio-graph"
VERSION = 1
LEGACY_SCHEMAS = {"wan2gp-wanflow-ui", "wan2gp-workflows-v2"}

INPUT_NODE_TYPES = {
    "input_image",
    "input_video",
    "input_audio",
    "input_mask_image",
    "input_mask_video",
    "load_media",
}
GENERATION_NODE_TYPES = {
    "generate_image",
    "edit_image",
    "inpaint_image",
    "generate_video",
    "edit_video",
    "inpaint_video",
    "generate_audio",
}
CONFIG_NODE_TYPES = {
    "resolution_config",
    "lora_stack",
    "sampling_config",
    "attention_config",
    "reference_composition",
}
TEXT_NODE_TYPES = {"text", "prompt"}
CANONICAL_TEXT_TYPE = "text"
PROMPT_ENHANCER_TYPES = {"prompt_enhancer"}
PROCESS_NODE_TYPES_V1 = {
    "last_frame",
    "extract_frame",
    "image_sequence",
    "video_probe",
    "postprocess",
    "ffmpeg_trim",
    "ffmpeg_concat",
    "ffmpeg_mux_audio",
    "ffmpeg_remove_audio",
    "ffmpeg_resize",
    "ffmpeg_fps",
}
DEFERRED_NODE_REASONS = {
    "ai_analyze": "Depends on AI runtime and vision models not wired into the native Studio graph engine yet.",
    "prompt_engineer": "Depends on the fork's AI runtime; deferred to a later release.",
    "mask_editor": "Interactive canvas editor is not part of the native Studio graph engine.",
    "magic_mask": "Depends on extra segmentation model weights and AI runtime.",
    "compare_ab": "Report comparison output is deferred to a later release.",
}
DEFERRED_NODE_TYPES = set(DEFERRED_NODE_REASONS)

V1_NODE_TYPES = (
    INPUT_NODE_TYPES
    | GENERATION_NODE_TYPES
    | CONFIG_NODE_TYPES
    | TEXT_NODE_TYPES
    | PROMPT_ENHANCER_TYPES
    | PROCESS_NODE_TYPES_V1
)
ALL_KNOWN_NODE_TYPES = V1_NODE_TYPES | DEFERRED_NODE_TYPES

# Port media types per plan §6.2 (paths on disk; text/prompt strings; config settings dicts).
PORT_TYPES = {"image", "video", "audio", "media", "mask", "text", "prompt", "config"}
MEDIA_PORT_TYPES = {"image", "video", "audio", "media", "mask"}
TEXT_PORT_TYPES = {"text", "prompt"}

# Allowed cross-kind media connections on edges (file extension / kind check happens on real files at runtime).
# mask -> image is allowed (mask image file can feed image inputs when intended? keep strict: mask only to mask,
# media is a wildcard that accepts any media source but target ports are validated against expected kind).
MEDIA_COMPATIBLE: dict[str, set[str]] = {
    "image": {"image", "media"},
    "mask": {"mask"},
    "video": {"video", "media"},
    "audio": {"audio", "media"},
    "media": {"image", "video", "audio", "media", "mask"},
}

ATTACHMENT_INPUT_KEYS = (
    "image_start",
    "image_end",
    "image_refs",
    "image_guide",
    "image_mask",
    "video_guide",
    "video_mask",
    "audio_guide",
)

_CONFIG_INPUT_KINDS = {
    "resolution_config": "resolution",
    "sampling_config": "sampling",
    "attention_config": "attention",
    "lora_stack": "lora",
    "reference_composition": "reference",
}

TYPE_TITLES: dict[str, str] = {
    "input_image": "Input Image",
    "input_video": "Input Video",
    "input_audio": "Input Audio",
    "input_mask_image": "Input Mask Image",
    "input_mask_video": "Input Mask Video",
    "load_media": "Load Media",
    "generate_image": "Generate Image",
    "edit_image": "Edit Image",
    "inpaint_image": "Inpaint Image",
    "generate_video": "Generate Video",
    "edit_video": "Edit Video",
    "inpaint_video": "Inpaint Video",
    "generate_audio": "Generate Audio",
    "resolution_config": "Resolution Config",
    "lora_stack": "LoRA Stack",
    "sampling_config": "Sampling Config",
    "attention_config": "Attention Config",
    "reference_composition": "Reference Composition",
    "text": "Text",
    "prompt": "Prompt",
    "prompt_enhancer": "Prompt Enhancer",
    "last_frame": "Last Frame",
    "extract_frame": "Extract Frame",
    "image_sequence": "Image Sequence",
    "video_probe": "Video Probe",
    "postprocess": "Postprocess",
    "ffmpeg_trim": "FFmpeg Trim",
    "ffmpeg_concat": "FFmpeg Concat",
    "ffmpeg_mux_audio": "FFmpeg Mux Audio",
    "ffmpeg_remove_audio": "FFmpeg Remove Audio",
    "ffmpeg_resize": "FFmpeg Resize",
    "ffmpeg_fps": "FFmpeg FPS",
}


def default_title(node_type: str) -> str:
    return TYPE_TITLES.get(node_type, node_type.replace("_", " ").title())


def _canonical_type(raw_type: Any) -> str:
    text = str(raw_type or "").strip()
    return CANONICAL_TEXT_TYPE if text == "prompt" else text


def _as_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if out == out else default


def _choice_strings(raw: Any) -> list[str]:
    if isinstance(raw, dict):
        raw = raw.get("choices") if "choices" in raw else raw.get("selection")
    if isinstance(raw, (list, tuple)):
        return [str(v or "") for v in raw if v is not None]
    return []


def _image_inputs_caps(model_def: dict[str, Any] | None) -> dict[str, bool]:
    if not isinstance(model_def, dict):
        return {"start": True, "end": True, "reference": True, "control": False, "inpaint": False}
    meta = model_def.get("metadata") if isinstance(model_def.get("metadata"), dict) else {}
    mi = meta.get("media_inputs") if isinstance(meta.get("media_inputs"), dict) else {}
    img = mi.get("image") if isinstance(mi.get("image"), dict) else None
    if img is not None and {"start", "end", "reference", "control"} <= set(img.keys()):
        return {
            "start": bool(img.get("start")),
            "end": bool(img.get("end")),
            "reference": bool(img.get("reference")),
            "control": bool(img.get("control")),
            "inpaint": bool(img.get("mask")) or bool(model_def.get("inpaint_support")),
        }
    allowed = str(model_def.get("image_prompt_types_allowed") or "")
    image_outputs = bool(model_def.get("image_outputs", False))
    ref_values = _choice_strings(model_def.get("image_ref_choices")) + _choice_strings(model_def.get("guide_custom_choices"))
    reference_choices = [v for v in ref_values if "F" not in v]
    has_reference = any("I" in v for v in reference_choices)
    guide_values = (
        _choice_strings(model_def.get("guide_preprocessing"))
        + _choice_strings(model_def.get("guide_custom_choices"))
        + _choice_strings(model_def.get("custom_video_selection"))
    )
    has_control = any("V" in v for v in guide_values)
    image_control = image_outputs and not bool(model_def.get("reference_video_enabled", False))
    mask_values = _choice_strings(model_def.get("mask_preprocessing"))
    img_map = img or {}
    return {
        "start": bool(img_map["start"]) if "start" in img_map else ("S" in allowed),
        "end": bool(img_map["end"]) if "end" in img_map else ("E" in allowed or bool(model_def.get("end_frames_always_enabled"))),
        "reference": bool(img_map["reference"]) if "reference" in img_map else has_reference,
        "control": bool(img_map["control"]) if "control" in img_map else ((image_control and has_control) or (image_outputs and bool(model_def.get("inpaint_support")))),
        "inpaint": bool(img_map["mask"]) if "mask" in img_map else (image_outputs and (any("A" in v for v in mask_values) or bool(model_def.get("inpaint_support")))),
    }


def _video_inputs_caps(model_def: dict[str, Any] | None) -> dict[str, bool]:
    if not isinstance(model_def, dict):
        return {"guide": True, "continue": True}
    meta = model_def.get("metadata") if isinstance(model_def.get("metadata"), dict) else {}
    mi = meta.get("media_inputs") if isinstance(meta.get("media_inputs"), dict) else {}
    vid = mi.get("video") if isinstance(mi.get("video"), dict) else None
    if vid is not None and {"control", "continue"} <= set(vid.keys()):
        return {
            "guide": bool(vid.get("control")) or bool(vid.get("reference")) or bool(model_def.get("video_edit")) or bool(model_def.get("inpaint_support")),
            "continue": bool(vid.get("continue")),
        }
    allowed = str(model_def.get("image_prompt_types_allowed") or "")
    image_outputs = bool(model_def.get("image_outputs", False))
    guide_values = (
        _choice_strings(model_def.get("guide_preprocessing"))
        + _choice_strings(model_def.get("guide_custom_choices"))
        + _choice_strings(model_def.get("custom_video_selection"))
    )
    has_guide = (not image_outputs) and (
        any("V" in v for v in guide_values)
        or "V" in allowed
        or "L" in allowed
        or bool(model_def.get("reference_video_enabled"))
        or bool(model_def.get("video_edit"))
        or bool(model_def.get("inpaint_support"))
    )
    vid_map = vid or {}
    return {
        "guide": bool(vid_map["control"]) if "control" in vid_map else has_guide,
        "continue": bool(vid_map["continue"]) if "continue" in vid_map else ("V" in allowed),
    }


def _audio_inputs_caps(model_def: dict[str, Any] | None) -> dict[str, bool]:
    if not isinstance(model_def, dict):
        return {"prompt": False, "reference": False}
    meta = model_def.get("metadata") if isinstance(model_def.get("metadata"), dict) else {}
    mi = meta.get("media_inputs") if isinstance(meta.get("media_inputs"), dict) else {}
    aud = mi.get("audio") if isinstance(mi.get("audio"), dict) else None
    if aud is not None and ("prompt" in aud or "reference" in aud):
        return {
            "prompt": bool(aud.get("prompt")),
            "reference": bool(aud.get("reference")),
        }
    return {
        "prompt": bool(model_def.get("any_audio_prompt")) or bool(model_def.get("audio_prompt_choices")),
        "reference": bool(model_def.get("reference_audio_enabled")),
    }


def _out(out_type: str, **extra: Any) -> dict[str, Any]:
    return {"direction": "out", "type": out_type, **extra}


def _in(in_type: str, *, optional: bool = True, variadic: bool = False, attachment: str | None = None, config_kind: str | None = None) -> dict[str, Any]:
    d: dict[str, Any] = {"direction": "in", "type": in_type, "optional": optional}
    if variadic:
        d["variadic"] = True
    if attachment:
        d["attachment"] = attachment
    if config_kind:
        d["config_kind"] = config_kind
    return d


def node_ports(node: dict[str, Any], model_defs: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """Server-side port table so frontend and engine never disagree on inputs."""
    node_type = _canonical_type(node.get("type"))
    params = node.get("params") if isinstance(node.get("params"), dict) else {}
    model_type = str(params.get("model_type") or "").strip()
    model_def = (model_defs or {}).get(model_type) if model_type and model_defs else None
    if model_def is None and isinstance(params.get("model"), dict):
        model_def = params["model"]

    if node_type in GENERATION_NODE_TYPES:
        output_type = "audio" if node_type == "generate_audio" else ("image" if node_type.endswith("_image") else "video")
        ports: dict[str, dict[str, Any]] = {"prompt": _in("prompt", optional=True)}
        icaps = _image_inputs_caps(model_def)
        vcaps = _video_inputs_caps(model_def)
        acaps = _audio_inputs_caps(model_def)

        if node_type in ("edit_image", "inpaint_image"):
            ports["image_start"] = _in("image", optional=False, attachment="image_start")
            if node_type == "edit_image" and (model_def is None or icaps["control"]):
                ports["image_guide"] = _in("image", optional=True, attachment="image_guide")
        elif node_type != "generate_audio":
            if model_def is None or icaps["start"]:
                ports["image_start"] = _in("image", optional=True, attachment="image_start")
            if model_def is not None and icaps["control"]:
                ports["image_guide"] = _in("image", optional=True, attachment="image_guide")

        if icaps["end"] and node_type not in ("inpaint_image", "generate_audio"):
            ports["image_end"] = _in("image", optional=True, attachment="image_end")
        if (model_def is None or icaps["reference"]) and node_type not in ("inpaint_video", "generate_audio"):
            ports["image_refs"] = _in("image", optional=True, variadic=True, attachment="image_refs")

        if node_type in ("edit_video", "inpaint_video") or (node_type == "generate_video" and (model_def is None or vcaps["guide"])):
            ports["video_guide"] = _in("video", optional=True, attachment="video_guide")
        if node_type == "inpaint_image":
            ports["image_mask"] = _in("mask", optional=True, attachment="image_mask")
        if node_type == "inpaint_video":
            ports["video_mask"] = _in("mask", optional=True, attachment="video_mask")
        if node_type == "generate_audio" or (model_def is not None and (acaps["prompt"] or acaps["reference"])):
            ports["audio_guide"] = _in("audio", optional=True, attachment="audio_guide")

        for port_name, kind in _CONFIG_INPUT_KINDS.items():
            if port_name in ("resolution_config", "reference_composition") and node_type == "generate_audio":
                continue
            ports[port_name] = _in("config", optional=True, config_kind=kind)
        ports["output"] = _out(output_type)
        return ports

    if node_type in CONFIG_NODE_TYPES:
        out_port = "stack" if node_type == "lora_stack" else "settings"
        kind = _CONFIG_INPUT_KINDS[node_type]
        return {out_port: _out("config", config_kind=kind)}
    if node_type == "text":
        return {"text": _out("text")}
    if node_type == "prompt_enhancer":
        return {
            "prompt": _in("prompt", optional=True),
            "images": _in("image", optional=True, variadic=True),
            "text": _out("text"),
        }
    if node_type in INPUT_NODE_TYPES:
        return {
            "input_image": {"image": _out("image")},
            "input_video": {"video": _out("video")},
            "input_audio": {"audio": _out("audio")},
            "input_mask_image": {"mask": _out("mask")},
            "input_mask_video": {"mask": _out("mask")},
            "load_media": {"media": _out("media")},
        }[node_type]
    if node_type in ("last_frame", "extract_frame"):
        return {"video": _in("video", optional=False), "image": _out("image")}
    if node_type == "image_sequence":
        return {"images": _in("image", optional=False, variadic=True), "video": _out("video")}
    if node_type == "video_probe":
        return {"video": _in("video", optional=False), "text": _out("text"), "metadata": _out("text")}
    if node_type == "postprocess":
        return {
            "media": _in("media", optional=True),
            "references": _in("image", optional=True, variadic=True),
            "audio": _in("audio", optional=True),
            "output": _out("media"),
        }
    if node_type == "ffmpeg_concat":
        return {"videos": _in("video", optional=False, variadic=True), "output": _out("video")}
    if node_type == "ffmpeg_mux_audio":
        return {"video": _in("video", optional=False), "audio": _in("audio", optional=False), "output": _out("video")}
    if node_type in ("ffmpeg_trim", "ffmpeg_resize", "ffmpeg_fps", "ffmpeg_remove_audio"):
        return {"video": _in("video", optional=False), "output": _out("video")}
    return {}


def ports_compatible(source_port: dict[str, Any], target_port: dict[str, Any]) -> bool:
    if not source_port or not target_port:
        return False
    src_type = str(source_port.get("type") or "")
    dst_type = str(target_port.get("type") or "")
    if source_port.get("direction") != "out" or target_port.get("direction") != "in":
        return False
    if src_type == "config" or dst_type == "config":
        if src_type != "config" or dst_type != "config":
            return False
        sk, dk = source_port.get("config_kind"), target_port.get("config_kind")
        return sk is None or dk is None or sk == dk
    if src_type in TEXT_PORT_TYPES and dst_type in TEXT_PORT_TYPES:
        return True
    if src_type in MEDIA_PORT_TYPES and dst_type in MEDIA_PORT_TYPES:
        return dst_type in MEDIA_COMPATIBLE.get(src_type, {src_type})
    return False


def normalize_graph(graph: Any) -> dict[str, Any]:
    """Normalize IR (or IR-like dict) into canonical ``wan2gp-studio-graph`` v1."""
    if not isinstance(graph, dict):
        raise ValueError("Graph must be a JSON object.")
    nodes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, raw in enumerate(graph.get("nodes") or []):
        if not isinstance(raw, dict):
            continue
        node_id = str(raw.get("id") or f"n{idx + 1}").strip() or f"n{idx + 1}"
        if node_id in seen_ids:
            # Keep identifiers unique deterministically.
            suffix = 2
            base = node_id
            while f"{base}_{suffix}" in seen_ids:
                suffix += 1
            node_id = f"{base}_{suffix}"
        seen_ids.add(node_id)
        ntype = _canonical_type(raw.get("type"))
        params = copy.deepcopy(raw.get("params")) if isinstance(raw.get("params"), dict) else {}
        if isinstance(raw.get("poseCamera"), dict) and "poseCamera" not in params:
            params["poseCamera"] = copy.deepcopy(raw["poseCamera"])
        pos = raw.get("position") if isinstance(raw.get("position"), dict) else {}
        # React Flow / legacy tuple positions handled too.
        if isinstance(raw.get("position"), (list, tuple)) and len(raw["position"]) >= 2:
            pos = {"x": raw["position"][0], "y": raw["position"][1]}
        nodes.append({
            "id": node_id,
            "type": ntype,
            "title": str(raw.get("title") or default_title(ntype)),
            "enabled": bool(raw.get("enabled", True)),
            "position": {"x": _as_float(pos.get("x"), 80 + idx * 40), "y": _as_float(pos.get("y"), 120 + (idx % 4) * 60)},
            "params": params,
            **({"ui": copy.deepcopy(raw["ui"])} if isinstance(raw.get("ui"), dict) else {}),
        })
    node_ids = {n["id"] for n in nodes}
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str, str]] = set()
    for idx, raw in enumerate(graph.get("edges") or []):
        if not isinstance(raw, dict):
            continue
        src = raw.get("source") if isinstance(raw.get("source"), dict) else {}
        tgt = raw.get("target") if isinstance(raw.get("target"), dict) else {}
        src_node = str(src.get("node") or raw.get("sourceNode") or "").strip()
        tgt_node = str(tgt.get("node") or raw.get("targetNode") or "").strip()
        src_port = str(src.get("port") or raw.get("sourceHandle") or "").strip()
        tgt_port = str(tgt.get("port") or raw.get("targetHandle") or "").strip()
        # React Flow flat edge support: source/sourceHandle/target/targetHandle strings.
        if isinstance(raw.get("source"), str):
            src_node = raw["source"]
        if isinstance(raw.get("target"), str):
            tgt_node = raw["target"]
        if not src_node or not tgt_node or src_node not in node_ids or tgt_node not in node_ids:
            continue
        key = (src_node, src_port, tgt_node, tgt_port)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        edges.append({
            "id": str(raw.get("id") or f"e{idx + 1}-{uuid.uuid4().hex[:6]}"),
            "source": {"node": src_node, "port": src_port},
            "target": {"node": tgt_node, "port": tgt_port},
        })

    out: dict[str, Any] = {
        "schema": SCHEMA,
        "version": VERSION,
        "id": str(graph.get("id") or uuid.uuid4().hex),
        "name": str(graph.get("name") or "Workflow"),
        "nodes": nodes,
        "edges": edges,
        "groups": copy.deepcopy(graph.get("groups")) if isinstance(graph.get("groups"), list) else [],
        "graph_settings": copy.deepcopy(graph.get("graph_settings")) if isinstance(graph.get("graph_settings"), dict)
        else (copy.deepcopy(graph.get("settings")) if isinstance(graph.get("settings"), dict) else {}),
    }
    if "ui" in graph and isinstance(graph["ui"], dict):
        out["ui"] = copy.deepcopy(graph["ui"])
    if "unsupported" in graph and isinstance(graph["unsupported"], dict):
        out["unsupported"] = copy.deepcopy(graph["unsupported"])
    return out


def normalize_legacy_graph(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Migrate legacy fork IR (``wan2gp-wanflow-ui`` / ``wan2gp-workflows-v2``) into Studio IR."""
    report: dict[str, Any] = {"migrated": False, "from_schema": payload.get("schema"), "remapped_ports": []}
    if not isinstance(payload, dict):
        raise ValueError("Legacy graph must be an object.")
    legacy_nodes = payload.get("nodes") if isinstance(payload.get("nodes"), list) else []
    node_types_by_id = {str(n.get("id")): _canonical_type(n.get("type")) for n in legacy_nodes if isinstance(n, dict)}

    # Remap fork generation input ports (image/video/mask/references/end_frame) to Studio attachment ports.
    def remap_port(target_node_id: str, port: str) -> str:
        ntype = node_types_by_id.get(target_node_id, "")
        if ntype in GENERATION_NODE_TYPES:
            mapped = {
                "image": "image_start" if ntype != "edit_image" else "image_guide",
                "video": "video_guide",
                "mask": "image_mask" if ntype in ("generate_image", "edit_image", "inpaint_image") else "video_mask",
                "references": "image_refs",
                "reference_videos": "video_guide",
                "end_frame": "image_end",
                "audio": "audio_guide",
            }.get(port, port)
            if mapped != port:
                report["remapped_ports"].append({"node": target_node_id, "from": port, "to": mapped})
            return mapped
        return port

    working = copy.deepcopy(payload)
    new_edges = []
    for edge in working.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        src = edge.get("source") if isinstance(edge.get("source"), dict) else {}
        tgt = edge.get("target") if isinstance(edge.get("target"), dict) else {}
        src_node = str(src.get("node") or "")
        tgt_node = str(tgt.get("node") or "")
        new_edges.append({
            **edge,
            "source": {"node": src_node, "port": str(src.get("port") or "")},
            "target": {"node": tgt_node, "port": remap_port(tgt_node, str(tgt.get("port") or ""))},
        })
    working["edges"] = new_edges

    # Legacy fork graph-level settings live under "settings".
    gs = working.get("graph_settings")
    if not isinstance(gs, dict) or not gs:
        legacy_settings = working.get("settings") if isinstance(working.get("settings"), dict) else {}
        gs = {k: v for k, v in legacy_settings.items() if k in ("unload_on_model_change", "unload_around_heavy_processing", "unload_models", "unload_each_model")}
    working["graph_settings"] = gs
    normalized = normalize_graph(working)
    # Carry unload flags from legacy settings verbatim.
    legacy_s = payload.get("settings") if isinstance(payload.get("settings"), dict) else {}
    for flag in ("unload_on_model_change", "unload_around_heavy_processing", "unload_models", "unload_each_model"):
        if flag in legacy_s and flag not in normalized["graph_settings"]:
            normalized["graph_settings"][flag] = legacy_s[flag]
    report["migrated"] = True
    return normalized, report


def topological_order(graph: dict[str, Any]) -> list[str]:
    """Kahn's algorithm over enabled+disabled edges (full graph order); raises ValueError listing cycle nodes."""
    nodes = [str(n.get("id")) for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")]
    node_set = set(nodes)
    adj: dict[str, list[str]] = {nid: [] for nid in nodes}
    indeg: dict[str, int] = {nid: 0 for nid in nodes}
    for edge in graph.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        src = edge.get("source") or {}
        tgt = edge.get("target") or {}
        s = src.get("node") if isinstance(src, dict) else src
        t = tgt.get("node") if isinstance(tgt, dict) else tgt
        if s in node_set and t in node_set and s != t:
            adj[s].append(t)
            indeg[t] += 1

    # Stable queue preserving declaration order of nodes.
    order_index = {nid: i for i, nid in enumerate(nodes)}
    queue = [nid for nid in nodes if indeg[nid] == 0]
    queue.sort(key=lambda nid: order_index[nid])
    result: list[str] = []
    while queue:
        nid = queue.pop(0)
        result.append(nid)
        for nxt in adj[nid]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                # Insert preserving original node order among ready nodes.
                insert_at = 0
                while insert_at < len(queue) and order_index[queue[insert_at]] < order_index[nxt]:
                    insert_at += 1
                queue.insert(insert_at, nxt)
    if len(result) != len(nodes):
        cycle_nodes = [nid for nid in nodes if nid not in set(result)]
        raise ValueError(f"Graph contains a cycle involving nodes: {', '.join(cycle_nodes)} (cycle_nodes={cycle_nodes})")
    return result


def validate_graph(graph: Any, model_defs: dict[str, dict[str, Any]] | None = None, *, require_valid_types: bool = True) -> dict[str, Any]:
    """Validate Studio IR. Returns ``{"ok", "errors", "warnings", "normalized"?}``."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(graph, dict):
        return {"ok": False, "errors": ["Graph must be an object."], "warnings": []}
    try:
        norm = normalize_graph(graph)
    except Exception as exc:
        return {"ok": False, "errors": [f"Invalid graph structure: {exc}"], "warnings": []}

    if graph.get("schema") not in (None, SCHEMA, *LEGACY_SCHEMAS):
        warnings.append(f"Unrecognized schema '{graph.get('schema')}' normalized as Studio IR.")

    nodes_by_id = {n["id"]: n for n in norm["nodes"]}
    ports_by_node: dict[str, dict[str, dict[str, Any]]] = {}
    for node in norm["nodes"]:
        ntype = node["type"]
        if ntype not in ALL_KNOWN_NODE_TYPES:
            errors.append(f"Node {node['id']} has unknown type '{ntype}'.")
            ports_by_node[node["id"]] = {}
            continue
        if ntype in DEFERRED_NODE_TYPES:
            errors.append(f"Node {node['id']} type '{ntype}' is deferred and not executable in this release: {DEFERRED_NODE_REASONS[ntype]}")
        if ntype in GENERATION_NODE_TYPES:
            model_type = str(node["params"].get("model_type") or "").strip()
            if not model_type:
                errors.append(f"Generation node {node['id']} ({ntype}) requires params.model_type.")
            elif model_defs is not None and model_type not in model_defs:
                errors.append(f"Generation node {node['id']} references unknown model_type '{model_type}'.")
        ports_by_node[node["id"]] = node_ports(node, model_defs)

    incoming_target_ports: set[tuple[str, str]] = set()
    for edge in norm["edges"]:
        s = edge["source"]
        t = edge["target"]
        if s["node"] not in nodes_by_id or t["node"] not in nodes_by_id:
            errors.append(f"Edge {edge['id']} references missing node ({s['node']} -> {t['node']}).")
            continue
        src_ports = ports_by_node.get(s["node"], {})
        tgt_ports = ports_by_node.get(t["node"], {})
        if not src_ports and nodes_by_id[s["node"]]["type"] not in ALL_KNOWN_NODE_TYPES:
            continue
        if not tgt_ports and nodes_by_id[t["node"]]["type"] not in ALL_KNOWN_NODE_TYPES:
            continue
        sp = src_ports.get(s["port"])
        tp = tgt_ports.get(t["port"])
        if sp is None:
            errors.append(f"Edge {edge['id']}: source port '{s['port']}' does not exist on node {s['node']} ({nodes_by_id[s['node']]['type']}).")
            continue
        if tp is None:
            errors.append(f"Edge {edge['id']}: target port '{t['port']}' does not exist on node {t['node']} ({nodes_by_id[t['node']]['type']}).")
            continue
        if s["node"] == t["node"]:
            errors.append(f"Edge {edge['id']}: self-loop on node {s['node']} is not allowed.")
        if not ports_compatible(sp, tp):
            errors.append(
                f"Edge {edge['id']} connects incompatible ports: {s['port']} ({sp.get('type')}) -> {t['port']} ({tp.get('type')})."
            )
        key = (t["node"], t["port"])
        if key in incoming_target_ports and not tp.get("variadic") and not tp.get("config_kind"):
            warnings.append(f"Multiple incoming edges on non-variadic input port {t['port']} of node {t['node']} (last value wins).")
        incoming_target_ports.add(key)
        # Disabled source node outputs are absent.
        if not nodes_by_id[s["node"]]["enabled"] and not tp.get("optional", True) and not nodes_by_id[t["node"]]["enabled"]:
            pass
        elif not nodes_by_id[s["node"]]["enabled"]:
            warnings.append(
                f"Edge {edge['id']} feeds node {t['node']} from disabled node {s['node']} — its output is unavailable at runtime."
            )

    try:
        topological_order(norm)
    except ValueError as exc:
        errors.append(str(exc))

    return {"ok": not errors, "errors": errors, "warnings": warnings}
