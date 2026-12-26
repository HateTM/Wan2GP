# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Context pre-scan for ComfyUI UI v0.4 importers (samplers, loaders, model patches, sinks)."""
from __future__ import annotations

from typing import Any

from .extractors import extract_model_hint, extract_resolution


def collect_sampler_contexts(
    raw_nodes: dict[str, dict[str, Any]],
    raw_order: list[str],
    raw_in_names: dict[str, list[str]],
    raw_links: list[list[Any]],
    mappings_by_key: dict[str, Any],
    widgets_by_key: dict[str, Any],
    absorbed_keys: set[str],
    resolve_through_reroute: Any,
) -> dict[str, dict[str, Any]]:
    """Propagate model hints, flow_shift, latent dims, media flags, and sink kind across ComfyUI links."""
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
            s_props = raw_nodes.get(skey, {}).get("properties") if isinstance(raw_nodes.get(skey, {}).get("properties"), dict) else None
            if t_map and t_map.role == "model_passthrough":
                if s_map and s_map.role == "model_loader":
                    hint = extract_model_hint(widgets_by_key.get(skey, {}), {}, s_props)
                    if hint:
                        lora_model_hints[tkey] = hint
                elif skey in lora_model_hints:
                    lora_model_hints[tkey] = lora_model_hints[skey]
            if t_map and t_map.role == "lora_loader" and s_map and s_map.role in ("model_loader", "model_passthrough", "lora_loader"):
                if skey in lora_model_hints:
                    lora_model_hints[tkey] = lora_model_hints[skey]
                elif skey in widgets_by_key:
                    hint = extract_model_hint(widgets_by_key[skey], {}, s_props)
                    if hint:
                        lora_model_hints[tkey] = hint
            if tkey in sampler_context:
                ctx = sampler_context[tkey]
                if s_map and s_map.role == "model_loader":
                    ctx["model_hint"] = extract_model_hint(widgets_by_key.get(skey, {}), {}, s_props)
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
