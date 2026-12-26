# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Studio native graph IR schema constants, node types, and canonical titles."""
from __future__ import annotations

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

SUBGRAPH_NODE_TYPE = "subgraph"

V1_NODE_TYPES = (
    INPUT_NODE_TYPES
    | GENERATION_NODE_TYPES
    | CONFIG_NODE_TYPES
    | TEXT_NODE_TYPES
    | PROMPT_ENHANCER_TYPES
    | PROCESS_NODE_TYPES_V1
)
# Macro container nodes are expanded before execution; they are not standalone palette node types.
ALL_KNOWN_NODE_TYPES = V1_NODE_TYPES | DEFERRED_NODE_TYPES | {SUBGRAPH_NODE_TYPE}

PORT_TYPES = {"image", "video", "audio", "media", "mask", "text", "prompt", "config"}
MEDIA_PORT_TYPES = {"image", "video", "audio", "media", "mask"}
TEXT_PORT_TYPES = {"text", "prompt"}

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

CONFIG_INPUT_KINDS = {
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
