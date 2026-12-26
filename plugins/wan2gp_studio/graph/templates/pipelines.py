"""Curated, ready-to-run pipelines over the core WanGP model families; the adapter binds their models and processors."""
from __future__ import annotations

from typing import Any

from .base import edge, node

PIPELINES = "pipelines"


def pipeline_templates() -> list[dict[str, Any]]:
    return [
        {
            "id": "pipe-t2i-upscale",
            "category": PIPELINES,
            "name": "Text → Image → Upscale",
            "description": "Write a prompt, generate an image with an installed Flux / Z-Image / Qwen Image model and upscale it.",
            "graph": {
                "name": "Text to Image and Upscale",
                "nodes": [
                    node("prompt1", "text", "Prompt", 60, 160, {"text": "A glass greenhouse at dusk, plants lit from within, rain on the panes"}),
                    node("gen1", "generate_image", "Generate Image", 380, 160, {"_role": "t2i"}),
                    node("up1", "postprocess", "Upscale Image", 700, 160, {"process_type": "spatial_upsampling", "_media": "image", "method": "lanczos", "parameters": {"multiplier": 2}}),
                ],
                "edges": [
                    edge("e1", "prompt1", "text", "gen1", "prompt"),
                    edge("e2", "gen1", "output", "up1", "media"),
                ],
            },
        },
        {
            "id": "pipe-i2v-upscale",
            "category": PIPELINES,
            "name": "Image → Video → Upscale",
            "description": "Animate a start image with an installed Wan / LTX2 / MiniMax H3 model, then upscale the video in space and time.",
            "graph": {
                "name": "Image to Video and Upscale",
                "nodes": [
                    node("img1", "input_image", "Start Image", 60, 120, {"path": ""}),
                    node("prompt1", "text", "Prompt", 60, 340, {"text": "Slow dolly in, hair and fabric moving in a light breeze"}),
                    node("gen1", "generate_video", "Generate Video", 360, 140, {"_role": "i2v"}),
                    node("up1", "postprocess", "Spatial Upscale", 680, 140, {"process_type": "spatial_upsampling", "_media": "video", "method": "lanczos", "parameters": {"multiplier": 2}}),
                    node("up2", "postprocess", "Temporal Upscale", 980, 140, {"process_type": "temporal_upsampling", "_media": "video", "method": "rife", "parameters": {"multiplier": 2}}),
                ],
                "edges": [
                    edge("e1", "img1", "image", "gen1", "image_start"),
                    edge("e2", "prompt1", "text", "gen1", "prompt"),
                    edge("e3", "gen1", "output", "up1", "media"),
                    edge("e4", "up1", "output", "up2", "media"),
                ],
            },
        },
        {
            "id": "pipe-video-control",
            "category": PIPELINES,
            "name": "Video → Control / Edit → New Video",
            "description": "Feed a source video as the motion guide of a VACE / control video model and describe the new scene.",
            "graph": {
                "name": "Video Control",
                "nodes": [
                    node("vid1", "input_video", "Source Video", 60, 160, {"path": ""}),
                    node("prompt1", "text", "Prompt", 60, 380, {"text": "The same motion, restyled as a neon-lit rainy street at night"}),
                    node("gen1", "generate_video", "Generate Video", 380, 180, {"_role": "video_control"}),
                ],
                "edges": [
                    edge("e1", "vid1", "video", "gen1", "video_guide"),
                    edge("e2", "prompt1", "text", "gen1", "prompt"),
                ],
            },
        },
        {
            "id": "pipe-image-edit",
            "category": PIPELINES,
            "name": "Image → Edit",
            "description": "Give an image and edit instructions to an installed image edit model (Qwen Image Edit / Kontext).",
            "graph": {
                "name": "Image Edit",
                "nodes": [
                    node("img1", "input_image", "Image to Edit", 60, 140, {"path": ""}),
                    node("prompt1", "text", "Edit Instructions", 60, 360, {"text": "Replace the sky with a thunderstorm, keep everything else unchanged"}),
                    node("gen1", "edit_image", "Edit Image", 400, 160, {"_role": "edit_image"}),
                ],
                "edges": [
                    edge("e1", "img1", "image", "gen1", "image_start"),
                    edge("e2", "prompt1", "text", "gen1", "prompt"),
                ],
            },
        },
        {
            "id": "pipe-bg-removal",
            "category": PIPELINES,
            "name": "Image → Remove Background",
            "description": "Cut the subject of an image out with the fibo2 RMBG model and get a transparent PNG.",
            "graph": {
                "name": "Background Removal",
                "nodes": [
                    node("img1", "input_image", "Image", 60, 160, {"path": ""}),
                    node("gen1", "generate_image", "Remove Background", 400, 160, {"_role": "bg_removal", "prompt": ""}),
                ],
                "edges": [edge("e1", "img1", "image", "gen1", "image_start")],
            },
        },
        {
            "id": "pipe-audio-music",
            "category": PIPELINES,
            "name": "Text → Music",
            "description": "Describe a track and generate it with an installed ACE-Step model.",
            "graph": {
                "name": "Music Generation",
                "nodes": [
                    node("prompt1", "text", "Style Prompt", 60, 120, {"text": "Cinematic orchestral score, slow build, strings and soft piano"}),
                    node("gen1", "generate_audio", "Generate Audio", 400, 120, {"_role": "audio"}),
                ],
                "edges": [edge("e1", "prompt1", "text", "gen1", "prompt")],
            },
        },
    ]
