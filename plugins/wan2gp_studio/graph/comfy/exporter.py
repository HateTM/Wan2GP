"""Lossless ComfyUI UI v0.4 exporter for Studio IR graphs."""
from __future__ import annotations

import copy
from typing import Any

from ..ir import SCHEMA, default_title, node_ports, normalize_graph


def export_comfyui_ui(
    graph: dict[str, Any],
    model_defs: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Export Studio IR into ComfyUI UI v0.4 JSON with lossless round-trip of unsupported nodes and links."""
    norm = normalize_graph(graph)
    ui_meta = (norm.get("ui") or {}).get("comfyui_ui") if isinstance(norm.get("ui"), dict) else None
    ui_meta = ui_meta if isinstance(ui_meta, dict) else {}

    comfy_nodes: list[dict[str, Any]] = []
    node_key: dict[str, int] = {}
    raw_key_to_idx: dict[str, int] = {}
    slot_maps: dict[str, dict[str, list[str]]] = {}

    def _append_exported_node(
        spec: dict[str, Any],
        *,
        studio_id: str | None = None,
        raw_source_id: str | None = None,
    ) -> int:
        key = len(comfy_nodes) + 1
        spec["id"] = key
        spec["order"] = key - 1
        comfy_nodes.append(spec)
        if studio_id:
            node_key[studio_id] = key
        if raw_source_id:
            raw_key_to_idx[str(raw_source_id)] = key
        return key

    for node in norm["nodes"]:
        ports = node_ports(node, model_defs)
        in_names = [name for name, p in ports.items() if p.get("direction") == "in"]
        out_names = [name for name, p in ports.items() if p.get("direction") == "out"]
        slot_maps[node["id"]] = {"in": in_names, "out": out_names}
        in_items = [{"name": name, "type": ports[name]["type"], "link": None} for name in in_names]
        out_items = [{"name": name, "type": ports[name]["type"], "links": []} for name in out_names]
        props: dict[str, Any] = {
            "studio_type": node["type"],
            "studio_params": copy.deepcopy(node["params"]),
            "studio_ports": {"in": in_names, "out": out_names},
        }
        node_ui = node.get("ui") if isinstance(node.get("ui"), dict) else {}
        if isinstance(node_ui.get("comfy_extra"), dict) and node_ui["comfy_extra"]:
            props["comfy_extra"] = copy.deepcopy(node_ui["comfy_extra"])
        _append_exported_node(
            {
                "type": node["type"],
                "title": node.get("title") or default_title(node["type"]),
                "mode": 0 if node.get("enabled", True) else 4,
                "pos": [node["position"]["x"], node["position"]["y"]],
                "size": [300, 180],
                "flags": {},
                "properties": props,
                "inputs": in_items,
                "outputs": out_items,
                "widgets_values": [],
            },
            studio_id=node["id"],
        )

    # Re-emit preserved ComfyUI comment notes.
    for note in (norm.get("ui") or {}).get("comfy_notes") or []:
        if not isinstance(note, dict):
            continue
        ntype = str(note.get("type") or "Note")
        note_spec: dict[str, Any] = {
            "type": ntype,
            "title": str(note.get("title") or ntype),
            "mode": 0,
            "pos": list(note.get("pos") or [0, 0]),
            "size": [260, 100],
            "flags": {},
            "properties": {"studio_preserved_note": True},
            "inputs": [],
            "outputs": [],
            "widgets_values": copy.deepcopy(note.get("widgets_values") or []),
        }
        if note.get("color"):
            note_spec["color"] = note["color"]
        if note.get("bgcolor"):
            note_spec["bgcolor"] = note["bgcolor"]
        _append_exported_node(note_spec, raw_source_id=str(note.get("source_id") or ""))

    # Re-emit lossless unsupported ComfyUI nodes.
    unsupported = norm.get("unsupported") if isinstance(norm.get("unsupported"), dict) else {}
    unsupported_by_uid: dict[str, int] = {}
    for u_node in unsupported.get("nodes") or []:
        if not isinstance(u_node, dict):
            continue
        uid = str(u_node.get("id") or "")
        fmt = str(u_node.get("format") or "comfyui-ui")
        props = copy.deepcopy(u_node.get("properties") if isinstance(u_node.get("properties"), dict) else {})
        props.setdefault("studio_unsupported_id", uid)
        if fmt == "comfyui-api":
            raw_inputs = u_node.get("raw_inputs") if isinstance(u_node.get("raw_inputs"), dict) else {}
            in_items = [
                {"name": str(k), "type": str(v[1]) if isinstance(v, list) and len(v) >= 2 else "*", "link": None}
                for k, v in raw_inputs.items()
            ]
            spec = {
                "type": str(u_node.get("class_type") or "Unknown"),
                "title": str(u_node.get("title") or u_node.get("class_type") or "Unsupported"),
                "mode": 0 if u_node.get("enabled", True) else 4,
                "pos": [
                    float((u_node.get("position") or {}).get("x", 0.0)),
                    float((u_node.get("position") or {}).get("y", 0.0)),
                ],
                "size": list(u_node.get("size") or [300, 180]),
                "flags": {},
                "properties": props,
                "inputs": in_items,
                "outputs": [{"name": "output", "type": "*", "links": []}],
                "widgets_values": [],
            }
        else:
            spec = {
                "type": str(u_node.get("class_type") or "Unknown"),
                "title": str(u_node.get("title") or u_node.get("class_type") or "Unsupported"),
                "mode": 0 if u_node.get("enabled", True) else 4,
                "pos": [
                    float((u_node.get("position") or {}).get("x", 0.0)),
                    float((u_node.get("position") or {}).get("y", 0.0)),
                ],
                "size": list(u_node.get("size") or [300, 180]),
                "flags": {},
                "properties": props,
                "inputs": copy.deepcopy(u_node.get("inputs") or []),
                "outputs": copy.deepcopy(u_node.get("outputs") or []),
                "widgets_values": copy.deepcopy(u_node.get("widgets_values") or []),
            }
        key = _append_exported_node(spec, raw_source_id=str(u_node.get("source_id") or ""))
        if uid:
            unsupported_by_uid[uid] = key

    def _resolve_export_key(ref_node_id: str, raw_node_id: str) -> int | None:
        if ref_node_id and ref_node_id in node_key:
            return node_key[ref_node_id]
        if ref_node_id and ref_node_id in unsupported_by_uid:
            return unsupported_by_uid[ref_node_id]
        if raw_node_id and str(raw_node_id) in raw_key_to_idx:
            return raw_key_to_idx[str(raw_node_id)]
        return None

    links: list[list[Any]] = []
    next_link_id = 0

    def _wire_link(src_idx: int, src_slot: int, tgt_idx: int, tgt_slot: int, link_type: str = "media") -> None:
        nonlocal next_link_id
        src_spec = comfy_nodes[src_idx - 1]
        tgt_spec = comfy_nodes[tgt_idx - 1]
        src_outs = src_spec.get("outputs") or []
        tgt_ins = tgt_spec.get("inputs") or []
        while len(src_outs) <= src_slot:
            src_outs.append({"name": f"out_{len(src_outs)}", "type": "*", "links": []})
        while len(tgt_ins) <= tgt_slot:
            tgt_ins.append({"name": f"in_{len(tgt_ins)}", "type": "*", "link": None})
        next_link_id += 1
        links.append([next_link_id, src_idx, src_slot, tgt_idx, tgt_slot, link_type or "media"])
        tgt_ins[tgt_slot]["link"] = next_link_id
        src_outs[src_slot].setdefault("links", []).append(next_link_id)

    for edge in norm["edges"]:
        src_id = edge["source"]["node"]
        tgt_id = edge["target"]["node"]
        src_map = slot_maps.get(src_id, {}).get("out", [])
        tgt_map = slot_maps.get(tgt_id, {}).get("in", [])
        if edge["source"]["port"] not in src_map or edge["target"]["port"] not in tgt_map:
            continue
        src_slot = src_map.index(edge["source"]["port"])
        tgt_slot = tgt_map.index(edge["target"]["port"])
        _wire_link(node_key[src_id], src_slot, node_key[tgt_id], tgt_slot, "media")

    # Re-emit preserved edges touching unsupported nodes.
    for u_edge in unsupported.get("edges") or []:
        if not isinstance(u_edge, dict):
            continue
        src_ref = u_edge.get("source") if isinstance(u_edge.get("source"), dict) else {}
        tgt_ref = u_edge.get("target") if isinstance(u_edge.get("target"), dict) else {}
        src_idx = _resolve_export_key(str(src_ref.get("node") or ""), str(src_ref.get("raw_node") or ""))
        tgt_idx = _resolve_export_key(str(tgt_ref.get("node") or ""), str(tgt_ref.get("raw_node") or ""))
        if src_idx is None or tgt_idx is None:
            continue
        src_spec = comfy_nodes[src_idx - 1]
        tgt_spec = comfy_nodes[tgt_idx - 1]
        src_outs = src_spec.get("outputs") or []
        tgt_ins = tgt_spec.get("inputs") or []
        s_slot = int(src_ref.get("slot", 0) or 0)
        t_slot = int(tgt_ref.get("slot", 0) or 0)
        s_port_name = str(src_ref.get("port") or "")
        t_port_name = str(tgt_ref.get("port") or "")
        for sid, k in node_key.items():
            if k == src_idx:
                out_names = slot_maps.get(sid, {}).get("out", [])
                if s_port_name in out_names:
                    s_slot = out_names.index(s_port_name)
                break
        else:
            for idx_o, o_item in enumerate(src_outs):
                if isinstance(o_item, dict) and o_item.get("name") == s_port_name:
                    s_slot = idx_o
                    break
        for tid, k in node_key.items():
            if k == tgt_idx:
                in_names = slot_maps.get(tid, {}).get("in", [])
                if t_port_name in in_names:
                    t_slot = in_names.index(t_port_name)
                break
        else:
            for idx_i, i_item in enumerate(tgt_ins):
                if isinstance(i_item, dict) and i_item.get("name") == t_port_name:
                    t_slot = idx_i
                    break
        _wire_link(src_idx, s_slot, tgt_idx, t_slot, str(u_edge.get("type") or "*"))

    return {
        "format": "comfyui-ui",
        "version": 0.4,
        "last_node_id": len(comfy_nodes),
        "last_link_id": next_link_id,
        "nodes": comfy_nodes,
        "links": links,
        "groups": copy.deepcopy(ui_meta.get("groups") or norm.get("groups") or []),
        "config": copy.deepcopy(ui_meta.get("config") or {}),
        "extra": {"studio_schema": SCHEMA, **(copy.deepcopy(ui_meta.get("extra") or {}))},
    }
