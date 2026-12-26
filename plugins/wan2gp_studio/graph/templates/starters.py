"""Basic one- and two-node starters on Studio native IR (v1); their generation nodes carry a model role the adapter resolves."""
from __future__ import annotations

import copy
from typing import Any

from .base import edge, node

BASICS = "basics"


def starter_templates() -> list[dict[str, Any]]:
    pose_seed_joints = {
        "shoulderL": {"x": 0, "y": 0, "z": 85},
        "shoulderR": {"x": 0, "y": 0, "z": -85},
        "elbowL": {"x": -35, "y": 0, "z": 0},
    }
    pose_camera = {
        "version": 1,
        "mapKind": "pose",
        "palette": "openpose-coco",
        "applyMode": "image_start",
        "targetKey": "image_start",
        "videoPromptTypePatch": "",
        "resolution": "1024x1024",
        "camera": {"position": [0, 1.05, 3.8], "target": [0, 0.98, 0], "fov": 40},
        "joints": pose_seed_joints,
        "rendered": {"mediaId": None, "path": "", "at": 0},
    }

    templates = [
        {
            "id": "t2i-text-config",
            "category": BASICS,
            "name": "Text → Generate Image (resolution config)",
            "description": "Text prompt node plus resolution_config feeding a text-to-image node.",
            "graph": ({
                "name": "Text to Image",
                "nodes": [
                    node("prompt1", "text", "Prompt", 60, 140, {"text": "A serene lake at sunrise, cinematic lighting"}),
                    node("res1", "resolution_config", "Resolution", 60, 360, {"resolution": "1024x1024"}),
                    node("gen1", "generate_image", "Generate Image", 420, 160, {"model_type": "", "_role": "t2i", "num_inference_steps": 8}),
                ],
                "edges": [
                    edge("e1", "prompt1", "text", "gen1", "prompt"),
                    edge("e2", "res1", "settings", "gen1", "resolution_config"),
                ],
            }),
        },
        {
            "id": "t2i-upscale",
            "category": BASICS,
            "name": "Generate Image → Spatial upscale",
            "description": "Generate an image and pass it into a spatial postprocess node.",
            "graph": ({
                "name": "Image and Upscale",
                "nodes": [
                    node("gen1", "generate_image", "Generate Image", 100, 140, {"model_type": "", "_role": "t2i", "prompt": "Studio portrait of a fox"}),
                    node("up1", "postprocess", "Spatial Upscale", 440, 140, {"process_type": "spatial_upsampling", "_media": "image", "method": "lanczos", "parameters": {"multiplier": 2}}),
                ],
                "edges": [edge("e1", "gen1", "output", "up1", "media")],
            }),
        },
        {
            "id": "i2v-basic",
            "category": BASICS,
            "name": "Input Image → Generate Video (I2V)",
            "description": "Image input wired to image_start of an image-to-video node.",
            "graph": ({
                "name": "Image to Video",
                "nodes": [
                    node("img1", "input_image", "Start Image", 80, 140, {"path": ""}),
                    node("gen1", "generate_video", "Generate Video", 420, 140, {"model_type": "", "_role": "i2v", "prompt": "Camera slowly dollies in"}),
                ],
                "edges": [edge("e1", "img1", "image", "gen1", "image_start")],
            }),
        },
        {
            "id": "pose-map-image",
            "category": BASICS,
            "name": "3D Pose preset → Generate Image",
            "description": "Generation node preloaded with studio_pose_camera joints/camera. Open it with Pose & Camera to render the pose map.",
            "graph": ({
                "name": "Pose to Image",
                "nodes": [
                    node("gen1", "generate_image", "Pose Guided Image", 120, 160, {
                        "model_type": "", "_role": "t2i",
                        "prompt": "Full-body portrait matching the pose map",
                        "poseCamera": copy.deepcopy(pose_camera),
                        "studio_pose_camera": copy.deepcopy(pose_camera),
                    }),
                ],
                "edges": [],
            }),
        },
        {
            "id": "video-trim-fps",
            "category": BASICS,
            "name": "Input Video → Trim → Change FPS",
            "description": "Non-ML ffmpeg trim and frame-rate conversion chain.",
            "graph": ({
                "name": "Video Trim and FPS",
                "nodes": [
                    node("vid1", "input_video", "Input Video", 60, 140, {"path": ""}),
                    node("trim1", "ffmpeg_trim", "Trim", 360, 140, {"start": 0, "duration": 5}),
                    node("fps1", "ffmpeg_fps", "24 FPS", 660, 140, {"fps": 24}),
                ],
                "edges": [
                    edge("e1", "vid1", "video", "trim1", "video"),
                    edge("e2", "trim1", "output", "fps1", "video"),
                ],
            }),
        },
        {
            "id": "lora-sampling-image",
            "category": BASICS,
            "name": "LoRA stack + sampling config → Generate Image",
            "description": "LoRA stack and sampling config nodes wired to one image generator.",
            "graph": ({
                "name": "LoRA and Sampling Image",
                "nodes": [
                    node("lora1", "lora_stack", "LoRA Stack", 60, 80, {"activated_loras": [], "loras_multipliers": ""}),
                    node("samp1", "sampling_config", "Sampling", 60, 300, {"num_inference_steps": 12, "guidance_scale": 4}),
                    node("gen1", "generate_image", "Generate Image", 420, 160, {"model_type": "", "_role": "t2i", "prompt": "Illustration of a red panda"}),
                ],
                "edges": [
                    edge("e1", "lora1", "stack", "gen1", "lora_stack"),
                    edge("e2", "samp1", "settings", "gen1", "sampling_config"),
                ],
            }),
        },
    ]
    return templates
