"""ComfyUI API prompt importer into Studio IR v1."""
from __future__ import annotations

import copy
from typing import Any

from ..ir import (
    DEFERRED_NODE_REASONS,
    V1_NODE_TYPES,
    default_title,
    node_ports,
    normalize_graph,
)
from .extractors import (
    build_sampler_params,
    build_unsupported_entry,
    extract_lora_entries,
    extract_media_filename,
    extract_model_hint,
    extract_prompt_text,
    extract_resolution,
    pick_port_by_slot,
    resolve_mapped_port_name,
    unique_node_id,
)
from .registry import DEFAULT_COMFY_REGISTRY, ComfyMappingRegistry, infer_upscale_method

_API_ABSORBED_ROLES = frozenset({
    "model_loader",
    "model_passthrough",
    "aux_loader",
    "upscale_model_loader",
    "decode_passthrough",
    "video_passthrough",
    "output_sink",
})


def _is_link_value(val: Any) -> bool:
    return isinstance(val, list) and len(val) >= 2 and isinstance(val[0], (str, int))


def import_comfyui_api(
    prompt: dict[str, Any],
    name: str | None,
    model_defs: dict[str, dict[str, Any]] | None = None,
    registry: ComfyMappingRegistry = DEFAULT_COMFY_REGISTRY,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Import a ComfyUI API prompt JSON map into Studio IR v1 with lossless unsupported preservation."""
    unsupported_report: list[dict[str, Any]] = []
    unsupported_nodes_graph: list[dict[str, Any]] = []
    mapped_report: list[dict[str, Any]] = []
    warnings: list[str] = []

    reroute_keys: set[str] = set()
    absorbed_keys: set[str] = set()
    for key, spec in prompt.items():
        if not isinstance(spec, dict):
            continue
        mapping = registry.get(str(spec.get("class_type") or ""))
        if mapping and mapping.role == "bypass":
            reroute_keys.add(str(key))
        elif mapping and mapping.role in _API_ABSORBED_ROLES:
            absorbed_keys.add(str(key))

    def _resolve_api_source(src_key: str, src_slot: int) -> tuple[str, int, float | None]:
        seen: set[str] = set()
        cur_key, cur_slot = str(src_key), int(src_slot)
        collected_shift: float | None = None
        while cur_key not in seen:
            seen.add(cur_key)
            spec = prompt.get(cur_key)
            if not isinstance(spec, dict):
                break
            mapping = registry.get(str(spec.get("class_type") or ""))
            raw_in = spec.get("inputs") if isinstance(spec.get("inputs"), dict) else {}
            if mapping and mapping.role == "model_passthrough" and "shift" in raw_in:
                try:
                    collected_shift = float(raw_in["shift"])
                except (TypeError, ValueError):
                    pass
            if not mapping or mapping.role not in ("bypass", "decode_passthrough", "model_passthrough", "video_passthrough"):
                break
            nxt = next((v for v in raw_in.values() if _is_link_value(v)), None)
            if nxt is None:
                break
            cur_key, cur_slot = str(nxt[0]), int(nxt[1]) if str(nxt[1]).isdigit() else 0
        return cur_key, cur_slot, collected_shift

    sampler_context: dict[str, dict[str, Any]] = {
        str(key): {
            "model_hint": "", "flow_shift": None, "sink_kind": "", "fps": None,
            "has_decode": False, "has_video_input": False, "has_image_input": False, "negative_text": "",
        }
        for key, spec in prompt.items()
        if isinstance(spec, dict) and (m := registry.get(str(spec.get("class_type") or ""))) is not None and m.role == "sampler"
    }

    for key, spec in prompt.items():
        if not isinstance(spec, dict):
            continue
        ct = str(spec.get("class_type") or "")
        mapping = registry.get(ct)
        raw_in = spec.get("inputs") if isinstance(spec.get("inputs"), dict) else {}
        if str(key) in sampler_context:
            ctx = sampler_context[str(key)]
            m_ref = raw_in.get("model")
            if _is_link_value(m_ref):
                ms_key, _, m_shift = _resolve_api_source(str(m_ref[0]), 0)
                if m_shift is not None:
                    ctx["flow_shift"] = m_shift
                ms_spec = prompt.get(ms_key) if isinstance(prompt.get(ms_key), dict) else {}
                hint = extract_model_hint(
                    {},
                    ms_spec.get("inputs") if isinstance(ms_spec.get("inputs"), dict) else {},
                    ms_spec.get("properties") if isinstance(ms_spec.get("properties"), dict) else None,
                )
                if hint:
                    ctx["model_hint"] = hint
            neg_ref = raw_in.get("negative")
            if _is_link_value(neg_ref):
                ns_key, _, _ = _resolve_api_source(str(neg_ref[0]), 0)
                ns_spec = prompt.get(ns_key) if isinstance(prompt.get(ns_key), dict) else {}
                ntext = extract_prompt_text({}, ns_spec.get("inputs") if isinstance(ns_spec.get("inputs"), dict) else {})
                if ntext:
                    ctx["negative_text"] = ntext
            for ik in ("start_image", "image", "video", "video_guide"):
                iv = raw_in.get(ik)
                if _is_link_value(iv):
                    is_key, _, _ = _resolve_api_source(str(iv[0]), 0)
                    is_spec = prompt.get(is_key) if isinstance(prompt.get(is_key), dict) else {}
                    is_map = registry.get(str(is_spec.get("class_type") or ""))
                    if is_map and is_map.studio_type == "input_video":
                        ctx["has_video_input"] = True
                    elif is_map and is_map.studio_type == "input_image":
                        ctx["has_image_input"] = True

        if mapping and mapping.role in ("output_sink", "video_passthrough"):
            if mapping.role == "video_passthrough":
                kind = "video"
                fps = raw_in.get("fps")
            else:
                kind = "audio" if "Audio" in ct else ("video" if ("Video" in ct or "WEBP" in ct or "WEBM" in ct) else "image")
                fps = raw_in.get("frame_rate", raw_in.get("fps"))
            frontier = [str(key)]
            visited: set[str] = set()
            while frontier:
                cur = frontier.pop()
                if cur in visited:
                    continue
                visited.add(cur)
                cur_spec = prompt.get(cur)
                if not isinstance(cur_spec, dict):
                    continue
                cur_in = cur_spec.get("inputs") if isinstance(cur_spec.get("inputs"), dict) else {}
                for v in cur_in.values():
                    if not _is_link_value(v):
                        continue
                    up_key, _, _ = _resolve_api_source(str(v[0]), 0)
                    if up_key in sampler_context:
                        sampler_context[up_key]["sink_kind"] = kind
                        if isinstance(fps, (int, float)) and fps > 0:
                            sampler_context[up_key]["fps"] = float(fps)
                    elif up_key in absorbed_keys:
                        frontier.append(up_key)

    used_ids: set[str] = set()
    nodes: list[dict[str, Any]] = []
    included: set[str] = set()
    key_to_id: dict[str, str] = {}
    negative_only_keys: set[str] = {
        str(spec["inputs"]["negative"][0])
        for spec in prompt.values()
        if isinstance(spec, dict) and isinstance(spec.get("inputs"), dict) and "negative" in spec["inputs"] and _is_link_value(spec["inputs"]["negative"])
    }

    for idx, (key, spec) in enumerate(prompt.items()):
        skey = str(key)
        if not isinstance(spec, dict) or skey in reroute_keys or skey in absorbed_keys:
            continue
        class_type = str(spec.get("class_type") or "")
        raw_inputs = spec.get("inputs") if isinstance(spec.get("inputs"), dict) else {}
        mapping = registry.get(class_type)
        pos = {"x": 80.0 + (idx % 5) * 260, "y": 120.0 + (idx // 5) * 180}

        if mapping is None:
            reason = f"ComfyUI class '{class_type}' has no Studio native node mapping (preserved losslessly)."
            uid = unique_node_id(skey, used_ids)
            unsupported_nodes_graph.append(
                build_unsupported_entry(
                    node_id=uid, source_id=skey, class_type=class_type, title=class_type or skey,
                    position=pos, enabled=True, reason=reason, fmt="comfyui-api", spec=spec,
                )
            )
            unsupported_report.append({"id": uid, "source_id": skey, "type": class_type or "unknown", "class_type": class_type, "reason": reason, "preserved": True})
            continue

        if mapping.role == "sampler":
            ctx = sampler_context.get(skey, {})
            has_context = bool(
                ctx.get("model_hint") or ctx.get("sink_kind")
                or ctx.get("has_video_input") or ctx.get("has_image_input") or class_type.startswith("WanVideo")
            )
            if not has_context:
                reason = f"ComfyUI sampler '{class_type}' has no connected model loader or output sink to infer a WanGP model (preserved losslessly)."
                uid = unique_node_id(skey, used_ids)
                unsupported_nodes_graph.append(
                    build_unsupported_entry(
                        node_id=uid, source_id=skey, class_type=class_type, title=class_type,
                        position=pos, enabled=True, reason=reason, fmt="comfyui-api", spec=spec,
                    )
                )
                unsupported_report.append({"id": uid, "source_id": skey, "type": class_type, "class_type": class_type, "reason": reason, "preserved": True})
                continue
            target_kind = ctx.get("sink_kind") or ("video" if (ctx.get("has_video_input") or class_type.startswith("WanVideo")) else "image")
            target_type = (
                "generate_audio" if target_kind == "audio"
                else ("edit_video" if (target_kind == "video" and ctx.get("has_video_input")) else ("generate_video" if target_kind == "video" else "generate_image"))
            )
            params, comfy_extra = build_sampler_params(
                {}, raw_inputs, model_hint=str(ctx.get("model_hint") or ""),
                sink_info={"fps": ctx.get("fps")}, latent_info={}, target_kind=target_kind, model_defs=model_defs,
            )
            if ctx.get("negative_text") and "negative_prompt" not in params:
                params["negative_prompt"] = ctx["negative_text"]
            if ctx.get("flow_shift") is not None and "flow_shift" not in params:
                params["flow_shift"] = ctx["flow_shift"]
            nid = unique_node_id(skey, used_ids)
            node: dict[str, Any] = {"id": nid, "type": target_type, "title": default_title(target_type), "enabled": True, "position": pos, "params": params}
            if comfy_extra:
                node["ui"] = {"comfy_extra": comfy_extra}
            nodes.append(node)
            included.add(skey)
            key_to_id[skey] = nid
            mapped_report.append({"source_id": skey, "from": class_type, "to": target_type, "node_id": nid})
            continue

        if mapping.role == "text_encode" and skey in negative_only_keys:
            text_val = extract_prompt_text({}, raw_inputs)
            if text_val:
                for s_ctx in sampler_context.values():
                    if not s_ctx.get("negative_text"):
                        s_ctx["negative_text"] = text_val
                continue

        target_type = mapping.studio_type or ""
        if not target_type or target_type not in V1_NODE_TYPES:
            reason = DEFERRED_NODE_REASONS.get(target_type or class_type, f"ComfyUI class '{class_type}' is deferred or unsupported (preserved losslessly).")
            uid = unique_node_id(skey, used_ids)
            unsupported_nodes_graph.append(
                build_unsupported_entry(
                    node_id=uid, source_id=skey, class_type=class_type, title=class_type or skey,
                    position=pos, enabled=True, reason=reason, fmt="comfyui-api", spec=spec,
                )
            )
            unsupported_report.append({"id": uid, "source_id": skey, "type": class_type or "unknown", "class_type": class_type, "reason": reason, "preserved": True})
            continue

        params = {k: copy.deepcopy(v) for k, v in raw_inputs.items() if not _is_link_value(v)}
        if mapping.role == "postprocess_spatial":
            upscale_hint = ""
            up_ref = raw_inputs.get("upscale_model")
            if _is_link_value(up_ref):
                up_spec = prompt.get(str(up_ref[0])) if isinstance(prompt.get(str(up_ref[0])), dict) else {}
                upscale_hint = extract_model_hint({}, up_spec.get("inputs") if isinstance(up_spec.get("inputs"), dict) else {})
            params = {"process_type": "spatial_upsampling", "method": infer_upscale_method(upscale_hint)}
        elif mapping.role == "postprocess_temporal":
            try:
                multiplier = max(2, int(float(raw_inputs.get("multiplier", 2))))
            except (TypeError, ValueError):
                multiplier = 2
            params = {"process_type": "temporal_upsampling", "method": "rife", "parameters": {"multiplier": multiplier}}
        elif mapping.role in ("primitive", "text_encode"):
            params = {"text": extract_prompt_text({}, raw_inputs)}
        elif mapping.role == "input_media":
            params = {"path": extract_media_filename({}, raw_inputs)}
        elif mapping.role == "latent_dims":
            res = extract_resolution({}, raw_inputs)
            params = {"resolution": res} if res else {}
        elif mapping.role == "lora_loader":
            loras, mults = extract_lora_entries({}, raw_inputs)
            params = {"activated_loras": loras, "loras_multipliers": mults}
        elif mapping.role == "bg_removal":
            params = {"model_type": "fibo2_rmbg3"}

        nid = unique_node_id(skey, used_ids)
        nodes.append({"id": nid, "type": target_type, "title": default_title(target_type), "enabled": True, "position": pos, "params": params})
        included.add(skey)
        key_to_id[skey] = nid
        mapped_report.append({"source_id": skey, "from": class_type, "to": target_type, "node_id": nid})

    nodes_by_id = {n["id"]: n for n in nodes}
    edges: list[dict[str, Any]] = []
    preserved_edges: list[dict[str, Any]] = []
    unsupported_by_source = {u["source_id"]: u["id"] for u in unsupported_nodes_graph}

    for key, spec in prompt.items():
        tkey = str(key)
        if not isinstance(spec, dict) or tkey in absorbed_keys or tkey in reroute_keys:
            continue
        raw_inputs = spec.get("inputs") if isinstance(spec.get("inputs"), dict) else {}
        tgt_unsupported = tkey not in included
        tgt_node = nodes_by_id[key_to_id[tkey]] if tkey in included else None
        tgt_ports = node_ports(tgt_node, model_defs) if tgt_node else {}
        tgt_map = registry.get(str(spec.get("class_type") or ""))
        t_aliases = tgt_map.input_aliases if tgt_map else None

        for in_name, value in raw_inputs.items():
            if not _is_link_value(value):
                continue
            skey, sslot, _ = _resolve_api_source(str(value[0]), int(value[1]) if str(value[1]).isdigit() else 0)
            if skey in absorbed_keys or skey in reroute_keys:
                continue
            if tgt_unsupported or skey not in included:
                src_uid = key_to_id.get(skey) or unsupported_by_source.get(skey, "")
                tgt_uid = key_to_id.get(tkey) or unsupported_by_source.get(tkey, "")
                preserved_edges.append({
                    "id": f"ue-{src_uid or skey}-{tgt_uid or tkey}-{len(preserved_edges)}",
                    "source": {"node": src_uid, "raw_node": skey, "port": f"out_{sslot}", "slot": sslot},
                    "target": {"node": tgt_uid, "raw_node": tkey, "port": str(in_name), "slot": 0},
                    "type": "",
                })
                continue
            src_node = nodes_by_id[key_to_id[skey]]
            src_ports = node_ports(src_node, model_defs)
            src_map = registry.get(str(prompt.get(skey, {}).get("class_type") or ""))
            s_aliases = src_map.output_aliases if src_map else None
            src_port = pick_port_by_slot(src_ports, sslot, "out")
            if not src_port and s_aliases:
                src_port = next((c for c in s_aliases.values() if c in src_ports and src_ports[c].get("direction") == "out"), "")
            tgt_port = in_name if in_name in tgt_ports else resolve_mapped_port_name(in_name, tgt_ports, "in", 0, t_aliases)
            if src_port and tgt_port:
                edges.append({
                    "id": f"e-{src_node['id']}-{tgt_node['id']}-{len(edges)}",
                    "source": {"node": src_node["id"], "port": src_port},
                    "target": {"node": tgt_node["id"], "port": tgt_port},
                })

    graph_extra: dict[str, Any] = {"name": str(name or "ComfyUI import"), "nodes": nodes, "edges": edges}
    if unsupported_nodes_graph or preserved_edges:
        graph_extra["unsupported"] = {"nodes": unsupported_nodes_graph, "edges": preserved_edges}

    graph = normalize_graph(graph_extra)
    report = {
        "format": "comfyui-api",
        "unsupported_nodes": unsupported_report,
        "mapped_nodes": mapped_report,
        "warnings": warnings,
        "migrated": False,
        "partial": bool(unsupported_report),
        "lossless_preserved": bool(unsupported_nodes_graph or preserved_edges),
        "preserved_unsupported_count": len(unsupported_nodes_graph),
        "preserved_edge_count": len(preserved_edges),
    }
    return graph, report
