"""Starter workflow templates on Studio native IR (v1)."""
from __future__ import annotations

import copy
from typing import Any

from .ir import normalize_graph

IMAGE_MODEL = "qwen_image_21_turbo_7B"
VIDEO_MODEL = "wan2_1_14B_i2v_480p"


def _node(nid: str, ntype: str, title: str, x: float, y: float, params: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "id": nid,
        "type": ntype,
        "title": title,
        "enabled": True,
        "position": {"x": x, "y": y},
        "params": params or {},
    }


def _edge(eid: str, s: str, sp: str, t: str, tp: str) -> dict[str, Any]:
    return {"id": eid, "source": {"node": s, "port": sp}, "target": {"node": t, "port": tp}}


def build_templates() -> list[dict[str, Any]]:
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
            "name": "Text → Generate Image (resolution config)",
            "description": "Text prompt node plus resolution_config feeding a text-to-image node.",
            "graph": normalize_graph({
                "name": "Text to Image",
                "nodes": [
                    _node("prompt1", "text", "Prompt", 60, 140, {"text": "A serene lake at sunrise, cinematic lighting"}),
                    _node("res1", "resolution_config", "Resolution", 60, 360, {"resolution": "1024x1024"}),
                    _node("gen1", "generate_image", "Generate Image", 420, 160, {"model_type": IMAGE_MODEL, "num_inference_steps": 8}),
                ],
                "edges": [
                    _edge("e1", "prompt1", "text", "gen1", "prompt"),
                    _edge("e2", "res1", "settings", "gen1", "resolution_config"),
                ],
            }),
        },
        {
            "id": "t2i-upscale",
            "name": "Generate Image → Spatial upscale",
            "description": "Generate an image and pass it into a spatial postprocess node.",
            "graph": normalize_graph({
                "name": "Image and Upscale",
                "nodes": [
                    _node("gen1", "generate_image", "Generate Image", 100, 140, {"model_type": IMAGE_MODEL, "prompt": "Studio portrait of a fox"}),
                    _node("up1", "postprocess", "Spatial Upscale", 440, 140, {"process_type": "spatial_upsampling", "method": "lanczos", "parameters": {"multiplier": 2}}),
                ],
                "edges": [_edge("e1", "gen1", "output", "up1", "media")],
            }),
        },
        {
            "id": "i2v-basic",
            "name": "Input Image → Generate Video (I2V)",
            "description": "Image input wired to image_start of an image-to-video node.",
            "graph": normalize_graph({
                "name": "Image to Video",
                "nodes": [
                    _node("img1", "input_image", "Start Image", 80, 140, {"path": ""}),
                    _node("gen1", "generate_video", "Generate Video", 420, 140, {"model_type": VIDEO_MODEL, "prompt": "Camera slowly dollies in"}),
                ],
                "edges": [_edge("e1", "img1", "image", "gen1", "image_start")],
            }),
        },
        {
            "id": "pose-map-image",
            "name": "3D Pose preset → Generate Image",
            "description": "Generation node preloaded with studio_pose_camera joints/camera. Open it with Pose & Camera to render the pose map.",
            "graph": normalize_graph({
                "name": "Pose to Image",
                "nodes": [
                    _node("gen1", "generate_image", "Pose Guided Image", 120, 160, {
                        "model_type": IMAGE_MODEL,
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
            "name": "Input Video → Trim → Change FPS",
            "description": "Non-ML ffmpeg trim and frame-rate conversion chain.",
            "graph": normalize_graph({
                "name": "Video Trim and FPS",
                "nodes": [
                    _node("vid1", "input_video", "Input Video", 60, 140, {"path": ""}),
                    _node("trim1", "ffmpeg_trim", "Trim", 360, 140, {"start": 0, "duration": 5}),
                    _node("fps1", "ffmpeg_fps", "24 FPS", 660, 140, {"fps": 24}),
                ],
                "edges": [
                    _edge("e1", "vid1", "video", "trim1", "video"),
                    _edge("e2", "trim1", "output", "fps1", "video"),
                ],
            }),
        },
        {
            "id": "lora-sampling-image",
            "name": "LoRA stack + sampling config → Generate Image",
            "description": "LoRA stack and sampling config nodes wired to one image generator.",
            "graph": normalize_graph({
                "name": "LoRA and Sampling Image",
                "nodes": [
                    _node("lora1", "lora_stack", "LoRA Stack", 60, 80, {"activated_loras": [], "loras_multipliers": ""}),
                    _node("samp1", "sampling_config", "Sampling", 60, 300, {"num_inference_steps": 12, "guidance_scale": 4}),
                    _node("gen1", "generate_image", "Generate Image", 420, 160, {"model_type": IMAGE_MODEL, "prompt": "Illustration of a red panda"}),
                ],
                "edges": [
                    _edge("e1", "lora1", "stack", "gen1", "lora_stack"),
                    _edge("e2", "samp1", "settings", "gen1", "sampling_config"),
                ],
            }),
        },
    ]
    return templates
