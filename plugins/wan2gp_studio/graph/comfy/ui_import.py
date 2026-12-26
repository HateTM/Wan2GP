"""ComfyUI UI v0.4 workflow importer into Studio IR v1."""
from __future__ import annotations

import copy
from typing import Any

from ..ir import (
    DEFERRED_NODE_REASONS,
    GENERATION_NODE_TYPES,
    INPUT_NODE_TYPES,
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
    resolve_mapped_port_name,
    unique_node_id,
)
from .registry import (
    DEFAULT_COMFY_REGISTRY,
    ComfyMappingRegistry,
    extract_io_names,
    extract_widget_dict,
    infer_upscale_method,
    infer_wan2gp_model_type,
)

_ABSORBED_ROLES = frozenset({
    "model_loader",
    "model_passthrough",
    "aux_loader",
    "upscale_model_loader",
    "decode_passthrough",
    "video_passthrough",
    "output_sink",
})


def _find_primary_incoming_link(raw_links: list[list[Any]], tgt_key: str) -> list[Any] | None:
    for link in raw_links:
        if str(link[3]) == str(tgt_key):
            return link
    return None


def _collect_sampler_contexts(
    raw_nodes: dict[str, dict[str, Any]],
    raw_order: list[str],
    raw_in_names: dict[str, list[str]],
    raw_links: list[list[Any]],
    mappings_by_key: dict[str, Any],
    widgets_by_key: dict[str, Any],
    absorbed_keys: set[str],
    resolve_through_reroute: Any,
) -> dict[str, dict[str, Any]]:
    sampler_context: dict[str, dict[str, Any]] = {}
    for key in raw_order:
        props = raw_nodes[key].get("properties") if isinstance(raw_nodes[key].get("properties"), dict) else {}
        raw_type = str(props.get("studio_type") or raw_nodes[key].get("type") or "")
        mapping = mappings_by_key[key]
        if (mapping and mapping.role == "sampler") or (
            not props.get("studio_type")
            and raw_type in ("KSampler", "KSamplerAdvanced", "SamplerCustom", "SamplerCustomAdvanced", "WanVideoSampler", "WanVideoAnimate")
        ):
            sampler_context[key] = {
                "model_hint": "",
                "flow_shift": None,
                "sink_kind": "",
                "fps": None,
                "has_decode": False,
                "has_video_input": False,
                "has_image_input": False,
                "negative_text": "",
                "latent_res": "",
                "latent_family": "",
                "video_length": None,
            }

    lora_model_hints: dict[str, str] = {}
    passthrough_shift: dict[str, float] = {}
    for key in raw_order:
        mapping = mappings_by_key[key]
        if mapping and mapping.role == "model_passthrough":
            w = widgets_by_key.get(key, {})
            if "shift" in w:
                try:
                    passthrough_shift[key] = float(w["shift"])
                except (TypeError, ValueError):
                    pass

    for _pass in range(4):
        for link in raw_links:
            _lid, src_key, src_slot, tgt_key, _tgt_slot, *rest = link
            skey, _sslot, _stype = resolve_through_reroute(str(src_key), int(src_slot), rest[0] if rest else "")
            tkey = str(tgt_key)
            s_map = mappings_by_key.get(skey)
            t_map = mappings_by_key.get(tkey)
            if t_map and t_map.role == "model_passthrough":
                if s_map and s_map.role == "model_loader":
                    hint = extract_model_hint(
                        widgets_by_key.get(skey, {}),
                        {},
                        raw_nodes.get(skey, {}).get("properties") if isinstance(raw_nodes.get(skey, {}).get("properties"), dict) else None,
                    )
                    if hint:
                        lora_model_hints[tkey] = hint
                elif skey in lora_model_hints:
                    lora_model_hints[tkey] = lora_model_hints[skey]
            if t_map and t_map.role == "lora_loader" and s_map and s_map.role in ("model_loader", "model_passthrough", "lora_loader"):
                if skey in lora_model_hints:
                    lora_model_hints[tkey] = lora_model_hints[skey]
                elif skey in widgets_by_key:
                    hint = extract_model_hint(
                        widgets_by_key[skey],
                        {},
                        raw_nodes.get(skey, {}).get("properties") if isinstance(raw_nodes.get(skey, {}).get("properties"), dict) else None,
                    )
                    if hint:
                        lora_model_hints[tkey] = hint
            if tkey in sampler_context:
                ctx = sampler_context[tkey]
                if s_map and s_map.role == "model_loader":
                    ctx["model_hint"] = extract_model_hint(
                        widgets_by_key.get(skey, {}),
                        {},
                        raw_nodes.get(skey, {}).get("properties") if isinstance(raw_nodes.get(skey, {}).get("properties"), dict) else None,
                    )
                elif s_map and s_map.role in ("lora_loader", "model_passthrough") and skey in lora_model_hints:
                    ctx["model_hint"] = lora_model_hints[skey]
                if str(src_key) in passthrough_shift and passthrough_shift[str(src_key)] is not None:
                    ctx["flow_shift"] = passthrough_shift[str(src_key)]
                elif s_map and s_map.role == "latent_dims":
                    raw_ltype = str(raw_nodes.get(skey, {}).get("type") or "")
                    if any(fam in raw_ltype.lower() for fam in ("wan", "ltx", "minimax")) and not ctx.get("latent_family"):
                        ctx["latent_family"] = raw_ltype
                    res = extract_resolution(widgets_by_key.get(skey, {}), {})
                    if res:
                        ctx["latent_res"] = res
                    w = widgets_by_key.get(skey, {})
                    for lk in ("length", "num_frames", "frames"):
                        if lk in w:
                            try:
                                ctx["video_length"] = int(float(w[lk]))
                            except (TypeError, ValueError):
                                pass
                elif s_map and s_map.role in ("input_media", "direct"):
                    st = s_map.studio_type or ""
                    if st in ("input_video", "ffmpeg_trim", "ffmpeg_resize", "ffmpeg_fps", "postprocess"):
                        ctx["has_video_input"] = True
                    elif st in ("input_image", "extract_frame", "last_frame"):
                        ctx["has_image_input"] = True

        for key in raw_order:
            mapping = mappings_by_key[key]
            if not mapping or mapping.role != "latent_dims":
                continue
            l_in = raw_in_names.get(key, [])
            for link in raw_links:
                if str(link[3]) != key:
                    continue
                tslot = int(link[4])
                in_name = (l_in[tslot] if 0 <= tslot < len(l_in) else "").lower()
                if in_name not in ("start_image", "first_frame", "end_image", "last_frame", "image", "reference_image", "ref_images", "control_video", "video"):
                    continue
                src_k, _ss, _st = resolve_through_reroute(str(link[1]), int(link[2]), link[5] if len(link) > 5 else "")
                s_map = mappings_by_key.get(src_k)
                if not s_map:
                    continue
                st = s_map.studio_type or ""
                for out_link in raw_links:
                    if str(out_link[1]) == key and str(out_link[3]) in sampler_context:
                        t_ctx = sampler_context[str(out_link[3])]
                        if st in ("input_video", "ffmpeg_trim", "ffmpeg_resize", "ffmpeg_fps", "postprocess") or in_name in ("control_video", "video"):
                            t_ctx["has_video_input"] = True
                        elif st in ("input_image", "extract_frame", "last_frame") or in_name in ("start_image", "first_frame", "end_image", "last_frame", "image", "reference_image", "ref_images"):
                            t_ctx["has_image_input"] = True

        for key in raw_order:
            mapping = mappings_by_key[key]
            if not mapping or mapping.role not in ("output_sink", "decode_passthrough", "video_passthrough"):
                continue
            kind = ""
            fps = None
            if mapping.role == "video_passthrough":
                kind = "video"
                w = widgets_by_key.get(key, {})
                if "fps" in w:
                    try:
                        fps = float(w["fps"])
                    except (TypeError, ValueError):
                        pass
            elif mapping.role == "output_sink":
                raw_type = str(raw_nodes[key].get("type") or "")
                if "Audio" in raw_type:
                    kind = "audio"
                elif "Video" in raw_type or "WEBP" in raw_type or "WEBM" in raw_type:
                    kind = "video"
                else:
                    kind = "image"
                w = widgets_by_key.get(key, {})
                for fk in ("frame_rate", "fps"):
                    if fk in w:
                        try:
                            fps = float(w[fk])
                            break
                        except (TypeError, ValueError):
                            pass
            frontier = [key]
            visited: set[str] = set()
            while frontier:
                cur = frontier.pop()
                if cur in visited:
                    continue
                visited.add(cur)
                for link in raw_links:
                    if str(link[3]) != cur:
                        continue
                    up_key, _up_slot, _up_type = resolve_through_reroute(str(link[1]), int(link[2]), link[5] if len(link) > 5 else "")
                    if up_key in sampler_context:
                        if kind:
                            sampler_context[up_key]["sink_kind"] = kind
                        if fps:
                            sampler_context[up_key]["fps"] = fps
                        if mapping.role == "decode_passthrough":
                            sampler_context[up_key]["has_decode"] = True
                    elif up_key in absorbed_keys or (
                        mappings_by_key.get(up_key)
                        and mappings_by_key[up_key].role in ("decode_passthrough", "video_passthrough", "lora_loader")
                    ):
                        frontier.append(up_key)
    return sampler_context


def import_comfyui_ui(
    payload: dict[str, Any],
    name: str | None,
    model_defs: dict[str, dict[str, Any]] | None = None,
    registry: ComfyMappingRegistry = DEFAULT_COMFY_REGISTRY,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Import a ComfyUI UI v0.4 JSON payload into Studio IR v1 with lossless unsupported preservation."""
    unsupported_report: list[dict[str, Any]] = []
    unsupported_nodes_graph: list[dict[str, Any]] = []
    comfy_notes: list[dict[str, Any]] = []
    mapped_report: list[dict[str, Any]] = []
    warnings: list[str] = []

    raw_nodes: dict[str, dict[str, Any]] = {}
    raw_order: list[str] = []
    raw_in_names: dict[str, list[str]] = {}
    raw_out_names: dict[str, list[str]] = {}
    mappings_by_key: dict[str, Any] = {}
    widgets_by_key: dict[str, dict[str, Any]] = {}

    for spec in payload.get("nodes") or []:
        if not isinstance(spec, dict) or "id" not in spec:
            continue
        key = str(spec["id"])
        raw_nodes[key] = spec
        raw_order.append(key)
        in_names, out_names = extract_io_names(spec)
        raw_in_names[key] = in_names
        raw_out_names[key] = out_names
        props = spec.get("properties") if isinstance(spec.get("properties"), dict) else {}
        raw_type = str(props.get("studio_type") or spec.get("type") or "")
        mapping = None if (props.get("studio_type") and isinstance(props.get("studio_params"), dict)) else registry.get(raw_type)
        mappings_by_key[key] = mapping
        widgets_by_key[key] = extract_widget_dict(spec, mapping)

    raw_links: list[list[Any]] = [
        link for link in (payload.get("links") or [])
        if isinstance(link, list) and len(link) >= 5
    ]
    reroute_keys: set[str] = {
        key
        for key, spec in raw_nodes.items()
        if (mappings_by_key[key] and mappings_by_key[key].role == "bypass")
        or str(spec.get("type") or "") in ("Reroute", "Reroute (rgthree)")
    }

    reroute_upstream: dict[str, tuple[str, int, Any]] = {}
    for link in raw_links:
        _lid, src_key, src_slot, tgt_key, _tgt_slot, *rest = link
        if str(tgt_key) in reroute_keys:
            reroute_upstream[str(tgt_key)] = (str(src_key), int(src_slot), rest[0] if rest else "")

    def _resolve_through_reroute(src_key: str, src_slot: int, link_type: Any) -> tuple[str, int, Any]:
        seen: set[str] = set()
        cur_key, cur_slot, cur_type = str(src_key), int(src_slot), link_type
        while cur_key in reroute_keys and cur_key not in seen:
            seen.add(cur_key)
            up = reroute_upstream.get(cur_key)
            if up is None:
                break
            cur_key, cur_slot, cur_type = up
        return cur_key, cur_slot, cur_type

    absorbed_keys: set[str] = {
        key for key in raw_order if mappings_by_key[key] and mappings_by_key[key].role in _ABSORBED_ROLES
    }

    def _trace_effective_source(src_key: str, src_slot: int, link_type: Any) -> tuple[str, int, Any, str]:
        seen: set[str] = set()
        cur_key, cur_slot, cur_type = _resolve_through_reroute(str(src_key), int(src_slot), link_type)
        while cur_key not in seen:
            seen.add(cur_key)
            mapping = mappings_by_key.get(cur_key)
            if not mapping:
                break
            if mapping.role in ("model_passthrough", "decode_passthrough", "video_passthrough"):
                parent = _find_primary_incoming_link(raw_links, cur_key)
                if parent is None:
                    break
                cur_key, cur_slot, cur_type = _resolve_through_reroute(parent[1], parent[2], parent[5] if len(parent) > 5 else cur_type)
                continue
            break
        return cur_key, cur_slot, cur_type, mapping.role if mapping else ""

    sampler_context = _collect_sampler_contexts(
        raw_nodes,
        raw_order,
        raw_in_names,
        raw_links,
        mappings_by_key,
        widgets_by_key,
        absorbed_keys,
        _resolve_through_reroute,
    )

    text_to_sampler_role: dict[str, set[str]] = {}
    for link in raw_links:
        skey, _ss, _st = _resolve_through_reroute(str(link[1]), int(link[2]), link[5] if len(link) > 5 else "")
        tkey = str(link[3])
        if tkey in raw_nodes:
            t_in = raw_in_names.get(tkey, [])
            t_slot = int(link[4])
            in_name = t_in[t_slot] if 0 <= t_slot < len(t_in) else ""
            text_to_sampler_role.setdefault(skey, set()).add("negative" if in_name.lower() in ("negative", "negative_prompt") else "other")
        if tkey in sampler_context and in_name.lower() in ("negative", "negative_prompt"):
            s_map = mappings_by_key.get(skey)
            if s_map and s_map.role == "text_encode":
                neg_val = extract_prompt_text(widgets_by_key.get(skey, {}), {})
                if neg_val:
                    sampler_context[tkey]["negative_text"] = neg_val

    used_ids: set[str] = set()
    nodes: list[dict[str, Any]] = []
    key_to_id: dict[str, str] = {}
    key_to_role: dict[str, str] = {}

    for key in raw_order:
        spec = raw_nodes[key]
        props = spec.get("properties") if isinstance(spec.get("properties"), dict) else {}
        is_studio_native = bool(props.get("studio_type") and isinstance(props.get("studio_params"), dict))
        raw_type = str(props.get("studio_type") or spec.get("type") or "")
        mapping = mappings_by_key[key]
        widgets = widgets_by_key[key]
        pos = spec.get("pos") if isinstance(spec.get("pos"), (list, tuple)) else [0.0, 0.0]
        position = {"x": float(pos[0]) if len(pos) > 0 else 0.0, "y": float(pos[1]) if len(pos) > 1 else 0.0}
        enabled = spec.get("mode", 0) != 4

        if key in reroute_keys or key in absorbed_keys:
            continue

        if mapping and mapping.role == "note":
            comfy_notes.append({
                "id": unique_node_id(key, used_ids),
                "source_id": key,
                "type": raw_type,
                "title": str(spec.get("title") or raw_type),
                "pos": [position["x"], position["y"]],
                "widgets_values": copy.deepcopy(spec.get("widgets_values") or []),
                "color": spec.get("color"),
                "bgcolor": spec.get("bgcolor"),
            })
            continue

        if is_studio_native:
            if raw_type not in V1_NODE_TYPES:
                reason = DEFERRED_NODE_REASONS.get(raw_type, f"Node class '{raw_type}' is not part of the Studio native graph engine.")
                uid = unique_node_id(key, used_ids)
                unsupported_nodes_graph.append(
                    build_unsupported_entry(
                        node_id=uid, source_id=key, class_type=raw_type, title=str(spec.get("title") or raw_type),
                        position=position, enabled=enabled, reason=reason, fmt="comfyui-ui", spec=spec,
                    )
                )
                unsupported_report.append({"id": uid, "source_id": key, "type": raw_type or "unknown", "class_type": raw_type, "reason": reason, "preserved": True})
                continue
            nid = unique_node_id(key, used_ids)
            node: dict[str, Any] = {
                "id": nid, "type": raw_type, "title": str(spec.get("title") or default_title(raw_type)),
                "enabled": enabled, "position": position, "params": copy.deepcopy(props["studio_params"]),
            }
            if isinstance(props.get("comfy_extra"), dict) and props["comfy_extra"]:
                node["ui"] = {"comfy_extra": copy.deepcopy(props["comfy_extra"])}
            nodes.append(node)
            key_to_id[key] = nid
            key_to_role[key] = "studio_native"
            continue

        if mapping is None:
            reason = DEFERRED_NODE_REASONS.get(raw_type, f"ComfyUI node class '{raw_type}' has no Studio native mapping yet (preserved losslessly).")
            uid = unique_node_id(key, used_ids)
            unsupported_nodes_graph.append(
                build_unsupported_entry(
                    node_id=uid, source_id=key, class_type=raw_type, title=str(spec.get("title") or raw_type),
                    position=position, enabled=enabled, reason=reason, fmt="comfyui-ui", spec=spec,
                )
            )
            unsupported_report.append({"id": uid, "source_id": key, "type": raw_type or "unknown", "class_type": raw_type, "reason": reason, "preserved": True})
            continue

        role = mapping.role
        if role == "sampler":
            ctx = sampler_context.get(key, {})
            has_context = bool(
                ctx.get("model_hint") or ctx.get("sink_kind") or ctx.get("has_decode")
                or ctx.get("has_video_input") or ctx.get("has_image_input") or raw_type.startswith("WanVideo")
            )
            if not has_context:
                reason = f"ComfyUI sampler '{raw_type}' has no connected model loader or output sink to infer a WanGP model (preserved losslessly)."
                uid = unique_node_id(key, used_ids)
                unsupported_nodes_graph.append(
                    build_unsupported_entry(
                        node_id=uid, source_id=key, class_type=raw_type, title=str(spec.get("title") or raw_type),
                        position=position, enabled=enabled, reason=reason, fmt="comfyui-ui", spec=spec,
                    )
                )
                unsupported_report.append({"id": uid, "source_id": key, "type": raw_type, "class_type": raw_type, "reason": reason, "preserved": True})
                continue
            target_kind = ctx.get("sink_kind") or (
                "video"
                if (ctx.get("has_video_input") or any(f in str(ctx.get("latent_family") or "").lower() for f in ("wan", "ltx", "minimax")) or raw_type.startswith("WanVideo"))
                else "image"
            )
            target_type = (
                "generate_audio" if target_kind == "audio"
                else ("edit_video" if (target_kind == "video" and ctx.get("has_video_input")) else ("generate_video" if target_kind == "video" else "generate_image"))
            )
            params, comfy_extra = build_sampler_params(
                widgets, {}, model_hint=str(ctx.get("model_hint") or ""),
                sink_info={"fps": ctx.get("fps")}, latent_info={"video_length": ctx.get("video_length")},
                target_kind=target_kind, model_defs=model_defs,
            )
            if ctx.get("negative_text") and "negative_prompt" not in params:
                params["negative_prompt"] = ctx["negative_text"]
            if ctx.get("flow_shift") is not None and "flow_shift" not in params:
                params["flow_shift"] = ctx["flow_shift"]
            nid = unique_node_id(key, used_ids)
            node = {"id": nid, "type": target_type, "title": str(spec.get("title") or default_title(target_type)), "enabled": enabled, "position": position, "params": params}
            if comfy_extra:
                node["ui"] = {"comfy_extra": comfy_extra}
            nodes.append(node)
            key_to_id[key] = nid
            key_to_role[key] = "sampler"
            mapped_report.append({"source_id": key, "from": raw_type, "to": target_type, "node_id": nid})
            continue

        if role == "bg_removal":
            nid = unique_node_id(key, used_ids)
            params = {"model_type": "fibo2_rmbg3"}
            if model_defs and "fibo2_rmbg3" not in model_defs:
                params["model_type"] = infer_wan2gp_model_type("rmbg", "image", model_defs) or "fibo2_rmbg3"
            nodes.append({
                "id": nid, "type": "generate_image", "title": str(spec.get("title") or "Remove Background"),
                "enabled": enabled, "position": position, "params": params, "ui": {"comfy_extra": {"comfy_type": raw_type}},
            })
            key_to_id[key] = nid
            key_to_role[key] = "sampler"
            mapped_report.append({"source_id": key, "from": raw_type, "to": "generate_image", "node_id": nid})
            continue

        if role == "text_encode":
            text_val = extract_prompt_text(widgets, {})
            if text_to_sampler_role.get(key, set()) == {"negative"} and text_val:
                for link in raw_links:
                    skey, _ss, _st = _resolve_through_reroute(str(link[1]), int(link[2]), link[5] if len(link) > 5 else "")
                    if skey == key and str(link[3]) in sampler_context:
                        sampler_context[str(link[3])]["negative_text"] = text_val
                continue
            nid = unique_node_id(key, used_ids)
            nodes.append({"id": nid, "type": "text", "title": str(spec.get("title") or raw_type), "enabled": enabled, "position": position, "params": {"text": text_val}})
            key_to_id[key] = nid
            key_to_role[key] = "text_encode"
            mapped_report.append({"source_id": key, "from": raw_type, "to": "text", "node_id": nid})
            continue

        if role == "postprocess_spatial":
            nid = unique_node_id(key, used_ids)
            upscale_model_name = ""
            for link in raw_links:
                if str(link[3]) == key:
                    skey, _ss, _st = _resolve_through_reroute(str(link[1]), int(link[2]), link[5] if len(link) > 5 else "")
                    s_map = mappings_by_key.get(skey)
                    if s_map and s_map.role == "upscale_model_loader":
                        upscale_model_name = extract_model_hint(widgets_by_key.get(skey, {}), {})
            nodes.append({
                "id": nid, "type": "postprocess", "title": str(spec.get("title") or "Spatial Upscale"),
                "enabled": enabled, "position": position,
                "params": {"process_type": "spatial_upsampling", "method": infer_upscale_method(upscale_model_name)},
                "ui": {"comfy_extra": {"comfy_type": raw_type, **({"upscale_model": upscale_model_name} if upscale_model_name else {})}},
            })
            key_to_id[key] = nid
            key_to_role[key] = "postprocess_spatial"
            mapped_report.append({"source_id": key, "from": raw_type, "to": "postprocess", "node_id": nid})
            continue

        if role == "postprocess_temporal":
            nid = unique_node_id(key, used_ids)
            try:
                mult_val = max(2, int(float(widgets.get("multiplier", 2))))
            except (TypeError, ValueError):
                mult_val = 2
            nodes.append({
                "id": nid, "type": "postprocess", "title": str(spec.get("title") or "Frame Interpolation"),
                "enabled": enabled, "position": position,
                "params": {"process_type": "temporal_upsampling", "method": "rife4", "parameters": {"multiplier": mult_val}},
                "ui": {"comfy_extra": {"comfy_type": raw_type}},
            })
            key_to_id[key] = nid
            key_to_role[key] = "postprocess_temporal"
            mapped_report.append({"source_id": key, "from": raw_type, "to": "postprocess", "node_id": nid})
            continue

        if role == "ffmpeg_resize":
            nid = unique_node_id(key, used_ids)
            params = {}
            if "width" in widgets and "height" in widgets:
                try:
                    params["width"] = int(float(widgets["width"]))
                    params["height"] = int(float(widgets["height"]))
                except (TypeError, ValueError):
                    pass
            nodes.append({
                "id": nid, "type": "ffmpeg_resize", "title": str(spec.get("title") or "Resize"),
                "enabled": enabled, "position": position, "params": params, "ui": {"comfy_extra": {"comfy_type": raw_type}},
            })
            key_to_id[key] = nid
            key_to_role[key] = "ffmpeg_resize"
            mapped_report.append({"source_id": key, "from": raw_type, "to": "ffmpeg_resize", "node_id": nid})
            continue

        target_type = mapping.studio_type or ""
        if not target_type or target_type not in V1_NODE_TYPES:
            reason = DEFERRED_NODE_REASONS.get(target_type or raw_type, f"ComfyUI node class '{raw_type}' is not executable in Studio native graph engine.")
            uid = unique_node_id(key, used_ids)
            unsupported_nodes_graph.append(
                build_unsupported_entry(
                    node_id=uid, source_id=key, class_type=raw_type, title=str(spec.get("title") or raw_type),
                    position=position, enabled=enabled, reason=reason, fmt="comfyui-ui", spec=spec,
                )
            )
            unsupported_report.append({"id": uid, "source_id": key, "type": raw_type or "unknown", "class_type": raw_type, "reason": reason, "preserved": True})
            continue

        nid = unique_node_id(key, used_ids)
        params = {}
        if role == "primitive":
            params["text"] = extract_prompt_text(widgets, {})
        elif role == "input_media":
            params["path"] = extract_media_filename(widgets, {})
        elif role == "latent_dims":
            res = extract_resolution(widgets, {})
            if res:
                params["resolution"] = res
        elif role == "lora_loader":
            loras, mults = extract_lora_entries(widgets, {})
            params["activated_loras"] = loras
            params["loras_multipliers"] = mults
        elif role == "direct":
            for k, v in widgets.items():
                if not isinstance(v, list):
                    params[k] = copy.deepcopy(v)
            if target_type in INPUT_NODE_TYPES and "path" not in params:
                path_val = extract_media_filename(widgets, {})
                if path_val:
                    params["path"] = path_val
            if target_type == "text" and "text" not in params:
                params["text"] = extract_prompt_text(widgets, {})
        nodes.append({"id": nid, "type": target_type, "title": str(spec.get("title") or default_title(target_type)), "enabled": enabled, "position": position, "params": params})
        key_to_id[key] = nid
        key_to_role[key] = role
        mapped_report.append({"source_id": key, "from": raw_type, "to": target_type, "node_id": nid})

    # Pass 2: Build Studio edges + lossless preserved unsupported edges.
    nodes_by_id = {n["id"]: n for n in nodes}
    edges: list[dict[str, Any]] = []
    preserved_edges: list[dict[str, Any]] = []
    unsupported_by_source = {u["source_id"]: u["id"] for u in unsupported_nodes_graph}

    def _edge_touches_unsupported(raw_key: str) -> bool:
        return raw_key in raw_nodes and raw_key not in key_to_id and raw_key not in absorbed_keys and raw_key not in reroute_keys

    for link in raw_links:
        link_id, src_key_raw, src_slot_raw, tgt_key_raw, tgt_slot_raw, *rest = link
        link_type = rest[0] if rest else ""
        skey, sslot, stype, _src_role = _trace_effective_source(str(src_key_raw), int(src_slot_raw), link_type)
        tkey = str(tgt_key_raw)
        tslot = int(tgt_slot_raw)

        if tkey in key_to_id and key_to_role.get(tkey) == "sampler":
            s_map = mappings_by_key.get(skey)
            if s_map and s_map.role == "latent_dims" and skey in key_to_id:
                tgt_node = nodes_by_id[key_to_id[tkey]]
                tgt_ports = node_ports(tgt_node, model_defs)
                if "resolution_config" in tgt_ports:
                    edges.append({
                        "id": f"l{link_id}",
                        "source": {"node": key_to_id[skey], "port": "settings"},
                        "target": {"node": tgt_node["id"], "port": "resolution_config"},
                    })
                l_in = raw_in_names.get(skey, [])
                port_map = {
                    "start_image": "image_start", "first_frame": "image_start", "image": "image_start",
                    "end_image": "image_end", "last_frame": "image_end",
                    "reference_image": "image_refs", "ref_images": "image_refs", "control_video": "video_control",
                }
                for sub_link in raw_links:
                    if str(sub_link[3]) != skey:
                        continue
                    sub_tslot = int(sub_link[4])
                    desired_port = port_map.get((l_in[sub_tslot] if 0 <= sub_tslot < len(l_in) else "").lower())
                    if not desired_port or desired_port not in tgt_ports:
                        continue
                    up_k, _us, _ut = _resolve_through_reroute(str(sub_link[1]), int(sub_link[2]), sub_link[5] if len(sub_link) > 5 else "")
                    if up_k in key_to_id:
                        up_node = nodes_by_id[key_to_id[up_k]]
                        up_ports = node_ports(up_node, model_defs)
                        out_pref = raw_out_names[up_k][int(sub_link[2])] if up_k in raw_out_names and 0 <= int(sub_link[2]) < len(raw_out_names[up_k]) else ""
                        up_port = resolve_mapped_port_name(out_pref, up_ports, "out", int(sub_link[2]), None)
                        if up_port:
                            edges.append({
                                "id": f"l{sub_link[0]}",
                                "source": {"node": up_node["id"], "port": up_port},
                                "target": {"node": tgt_node["id"], "port": desired_port},
                            })
                continue

        if _edge_touches_unsupported(tkey) or _edge_touches_unsupported(skey):
            src_uid = key_to_id.get(skey) or unsupported_by_source.get(skey, "")
            tgt_uid = key_to_id.get(tkey) or unsupported_by_source.get(tkey, "")
            src_port_name = (
                raw_out_names[skey][sslot]
                if skey in raw_out_names and 0 <= sslot < len(raw_out_names[skey])
                else (raw_out_names[str(src_key_raw)][int(src_slot_raw)] if str(src_key_raw) in raw_out_names and 0 <= int(src_slot_raw) < len(raw_out_names[str(src_key_raw)]) else f"out_{sslot}")
            )
            tgt_port_name = raw_in_names[tkey][tslot] if tkey in raw_in_names and 0 <= tslot < len(raw_in_names[tkey]) else f"in_{tslot}"
            preserved_edges.append({
                "id": f"ul{link_id}",
                "source": {"node": src_uid, "raw_node": skey, "port": src_port_name, "slot": sslot},
                "target": {"node": tgt_uid, "raw_node": tkey, "port": tgt_port_name, "slot": tslot},
                "type": str(stype or link_type or ""),
            })
            continue

        if skey in absorbed_keys or tkey in absorbed_keys or skey not in key_to_id or tkey not in key_to_id:
            continue

        src_node = nodes_by_id[key_to_id[skey]]
        tgt_node = nodes_by_id[key_to_id[tkey]]
        src_ports = node_ports(src_node, model_defs)
        tgt_ports = node_ports(tgt_node, model_defs)
        studio_ports_meta = (raw_nodes[tkey].get("properties") or {}).get("studio_ports") if isinstance(raw_nodes[tkey].get("properties"), dict) else None

        s_pref = raw_out_names[skey][sslot] if skey in raw_out_names and 0 <= sslot < len(raw_out_names[skey]) else None
        t_pref = raw_in_names[tkey][tslot] if tkey in raw_in_names and 0 <= tslot < len(raw_in_names[tkey]) else None
        if isinstance(studio_ports_meta, dict):
            s_list = studio_ports_meta.get("out") or []
            t_list = studio_ports_meta.get("in") or []
            if 0 <= sslot < len(s_list):
                s_pref = str(s_list[sslot])
            if 0 <= tslot < len(t_list):
                t_pref = str(t_list[tslot])

        s_aliases = mappings_by_key[skey].output_aliases if mappings_by_key.get(skey) else None
        t_aliases = mappings_by_key[tkey].input_aliases if mappings_by_key.get(tkey) else None
        src_port = resolve_mapped_port_name(s_pref or "", src_ports, "out", sslot, s_aliases)
        if key_to_role.get(skey) == "lora_loader" and tgt_node["type"] in GENERATION_NODE_TYPES and "lora_stack" in tgt_ports:
            tgt_port = "lora_stack"
        else:
            tgt_port = resolve_mapped_port_name(
                t_pref or "", tgt_ports, "in", tslot, t_aliases,
                source_port=src_ports.get(src_port) if src_port else None,
            )

        if key_to_role.get(skey) == "lora_loader" and key_to_role.get(tkey) == "lora_loader":
            continue
        if not src_port or not tgt_port:
            warnings.append(f"Link {link_id} skipped: ports out of range ({src_port!r} -> {tgt_port!r}).")
            continue

        edges.append({
            "id": f"l{link_id}",
            "source": {"node": src_node["id"], "port": src_port},
            "target": {"node": tgt_node["id"], "port": tgt_port},
        })

    graph_extra: dict[str, Any] = {
        "name": str(name or "ComfyUI UI import"),
        "nodes": nodes,
        "edges": edges,
        "groups": copy.deepcopy(payload.get("groups") or []) if isinstance(payload.get("groups"), list) else [],
    }
    if comfy_notes:
        graph_extra["ui"] = {"comfy_notes": comfy_notes}
    if unsupported_nodes_graph or preserved_edges:
        graph_extra["unsupported"] = {"nodes": unsupported_nodes_graph, "edges": preserved_edges}

    graph = normalize_graph(graph_extra)
    report: dict[str, Any] = {
        "format": "comfyui-ui",
        "unsupported_nodes": unsupported_report,
        "mapped_nodes": mapped_report,
        "warnings": warnings,
        "migrated": False,
        "partial": bool(unsupported_report),
        "lossless_preserved": bool(unsupported_nodes_graph or preserved_edges or comfy_notes),
        "preserved_unsupported_count": len(unsupported_nodes_graph),
        "preserved_edge_count": len(preserved_edges),
    }
    return graph, report
