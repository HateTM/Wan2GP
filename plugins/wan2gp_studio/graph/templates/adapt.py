# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Adapt a starter template to the WanGP models and processors this installation actually has."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from ..ir import GENERATION_NODE_TYPES, node_ports, normalize_graph
from ..processors.params import FALLBACK_METHODS

IMAGE = "image"
VIDEO = "video"
AUDIO = "audio"

#: Substrings matched against a model's ``family`` and ``model_type``, in order of preference.
FAMILY_HINTS = {
    "t2i": ("qwen_image", "flux", "z_image", "zimage", "sd3", "sdxl"),
    "edit_image": ("qwen_image_edit", "kontext", "edit"),
    "bg_removal": ("rmbg",),
    "i2v": ("wan2_1_14B_i2v", "i2v", "ltx", "h3", "wan"),
    "video_control": ("vace", "control", "animate", "wan"),
    "audio": ("ace_step", "acestep", "audio", "tts"),
}


@dataclass(frozen=True)
class Role:
    """What a generation node in a template needs from a model."""

    id: str
    output: str
    families: tuple[str, ...]
    ports: tuple[str, ...] = ()
    default: str = ""
    #: Substrings that disqualify a model however well its family matches (an edit model is no text-to-image pick).
    avoid: tuple[str, ...] = ()

    def label(self) -> str:
        return {
            "t2i": "text-to-image model (Flux / Z-Image / Qwen Image)",
            "edit_image": "image edit model (Qwen Image Edit / Kontext)",
            "bg_removal": "background removal model (fibo2_rmbg3)",
            "i2v": "image-to-video model (Wan / LTX2 / MiniMax H3)",
            "video_control": "video control model (VACE / Wan Control)",
            "audio": "audio generation model (ACE-Step)",
        }[self.id]


T2I = Role("t2i", IMAGE, FAMILY_HINTS["t2i"], default="qwen_image_21_turbo_7B", avoid=("edit", "kontext", "rmbg"))
EDIT_IMAGE = Role("edit_image", IMAGE, FAMILY_HINTS["edit_image"], ("image_start",), default="qwen_image_21_turbo_7B")
BG_REMOVAL = Role("bg_removal", IMAGE, FAMILY_HINTS["bg_removal"], ("image_start",), default="fibo2_rmbg3")
#: Needs no port: with only a text-to-video model installed the start image is left out and the template still runs.
I2V = Role("i2v", VIDEO, FAMILY_HINTS["i2v"], default="wan2_1_14B_i2v_480p")
VIDEO_CONTROL = Role("video_control", VIDEO, FAMILY_HINTS["video_control"], ("video_guide",), default="wan2_1_14B_i2v_480p")
AUDIO_GEN = Role("audio", AUDIO, FAMILY_HINTS["audio"], default="ace_step_1_5_turbo")


@dataclass
class Adapter:
    """Resolves template placeholders against one installation."""

    models: list[dict[str, Any]] = field(default_factory=list)
    model_defs: dict[str, dict[str, Any]] = field(default_factory=dict)
    processes: list[dict[str, Any]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    bound: dict[str, str] = field(default_factory=dict)

    def ports(self, node_type: str, model_type: str) -> dict[str, Any]:
        model_def = self.model_defs.get(model_type)
        return node_ports(
            {"type": node_type, "params": {"model_type": model_type}},
            {model_type: model_def} if model_def else None,
        )

    def pick_model(self, node_type: str, role: Role) -> str:
        candidates = [m for m in self.models if role.output in _outputs(m) and not _matches(m, role.avoid)]
        available = [m for m in candidates if _is_available(m)]
        if available:
            candidates = available
        chosen = ""
        for hint in role.families:
            chosen = next(
                (str(m["model_type"]) for m in candidates if _matches(m, (hint,)) and self._has(node_type, m, role)),
                "",
            )
            if chosen:
                break
        if not chosen:
            # No model of the preferred families: any installed model with the output (and ports) will do.
            chosen = next((str(m["model_type"]) for m in candidates if self._has(node_type, m, role)), "")
        if not chosen:
            if role.default:
                self.missing.append(f"No installed {role.label()}")
            return role.default
        return chosen

    def _has(self, node_type: str, model: dict[str, Any], role: Role) -> bool:
        return all(port in self.ports(node_type, str(model["model_type"])) for port in role.ports)

    def pick_process(self, process_type: str, media: str) -> str:
        usable = [
            p for p in self.processes
            if p.get("type") == process_type and p.get("status") == "enabled"
            and media in (p.get("media") or []) and (p.get("weights") or {}).get("status") in ("installed", "not_required", "unknown")
        ]
        if usable:
            return str(usable[0]["id"])
        method = str(FALLBACK_METHODS.get(process_type, "")).rstrip("0123456789") or "lanczos"
        if any(p.get("type") == process_type for p in self.processes):
            self.missing.append(f"No enabled {process_type.replace('_', ' ')} processor for {media} with installed weights")
        else:
            self.notes.append(f"WanGP reports no {process_type.replace('_', ' ')} processors; '{method}' is the usual one")
        return method

    def finish(self, template: dict[str, Any]) -> dict[str, Any]:
        """Bind roles, drop the edges the chosen models have no port for and remove the nodes they orphan."""
        graph = copy.deepcopy(template["graph"])
        for node in graph["nodes"]:
            params = node.setdefault("params", {})
            role = _ROLE_BY_ID.get(str(params.pop("_role", "")))
            if role is None:
                continue
            node_type = node["type"]
            model_type = self.pick_model(node_type, role)
            params["model_type"] = model_type
            self.bound[node["id"]] = model_type
        for node in graph["nodes"]:
            if node["type"] != "postprocess":
                continue
            params = node.setdefault("params", {})
            params["method"] = self.pick_process(str(params.get("process_type")), str(params.pop("_media", "video")))

        ports_of = {node["id"]: self.ports(node["type"], node["params"]["model_type"]) for node in graph["nodes"] if node["type"] in GENERATION_NODE_TYPES}
        kept_edges = []
        for edge in graph["edges"]:
            if edge["target"]["node"] not in ports_of or edge["target"]["port"] in ports_of[edge["target"]["node"]]:
                kept_edges.append(edge)
            else:
                target = graph_node(graph, edge["target"]["node"])
                self.notes.append(
                    f"'{target['title']}' has no '{edge['target']['port']}' input on model {target['params']['model_type']}; that input is left out"
                )
        graph["edges"] = kept_edges
        wired = {e["source"]["node"] for e in kept_edges} | {e["target"]["node"] for e in kept_edges}
        graph["nodes"] = [node for node in graph["nodes"] if node["type"] in GENERATION_NODE_TYPES or node["id"] in wired]
        template["graph"] = normalize_graph(graph)
        return template


def graph_node(graph: dict[str, Any], node_id: str) -> dict[str, Any]:
    return next(node for node in graph["nodes"] if node["id"] == node_id)


_ROLE_BY_ID = {role.id: role for role in (T2I, EDIT_IMAGE, BG_REMOVAL, I2V, VIDEO_CONTROL, AUDIO_GEN)}


def _outputs(model: dict[str, Any]) -> list[str]:
    out = model.get("main_output")
    return [str(v) for v in out] if isinstance(out, (list, tuple)) else ([str(out)] if out else [])


def _matches(model: dict[str, Any], hints: tuple[str, ...]) -> bool:
    return any(hint in str(model.get("family") or "").lower() or hint in str(model["model_type"]).lower() for hint in hints)


def _is_available(model: dict[str, Any]) -> bool:
    availability = model.get("availability")
    return not isinstance(availability, dict) or bool(availability.get("available", True))
