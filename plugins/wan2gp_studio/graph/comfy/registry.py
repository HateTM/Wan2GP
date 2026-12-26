"""Declarative ComfyUI -> Studio IR node mapping registry (WF-003).

Maps ComfyUI core, V3/Wan/LTX/MiniMax H3/ACE/Qwen/Flux, WanVideoWrapper,
VideoHelperSuite (VHS), Upscale/VFI, LoRA and utility nodes into executable
WanGP Studio IR v1 nodes while keeping unmapped parameters and unsupported
nodes lossless for round-trip export.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any

from ..ir import V1_NODE_TYPES


@dataclass(frozen=True)
class ComfyNodeMapping:
    """Declarative mapping entry from ComfyUI class_type(s) to a Studio IR role."""

    role: str
    studio_type: str | None = None
    description: str = ""
    widget_names: tuple[str, ...] = ()
    input_aliases: dict[str, str] = field(default_factory=dict)
    output_aliases: dict[str, str] = field(default_factory=dict)


class ComfyMappingRegistry:
    """Extensible registry of ComfyUI class_type -> Studio IR mapping rules."""

    def __init__(self) -> None:
        self._by_class: dict[str, ComfyNodeMapping] = {}

    def register(self, *class_types: str, mapping: ComfyNodeMapping) -> None:
        for cls in class_types:
            key = str(cls or "").strip()
            if key:
                self._by_class[key] = mapping

    def get(self, class_type: str) -> ComfyNodeMapping | None:
        return self._by_class.get(str(class_type or "").strip())

    def list_supported_classes(self) -> list[str]:
        return sorted(self._by_class.keys())


def _build_default_registry() -> ComfyMappingRegistry:
    reg = ComfyMappingRegistry()

    # 1. Pure editor bypass / annotation nodes.
    reg.register(
        "Reroute",
        "Reroute (rgthree)",
        mapping=ComfyNodeMapping(role="bypass", description="Transparent wire reroute"),
    )
    reg.register(
        "Note",
        "MarkdownNote",
        mapping=ComfyNodeMapping(role="note", description="Non-executable ComfyUI comment note"),
    )

    # 2. Primitive & text / prompt encoding nodes.
    reg.register(
        "PrimitiveNode",
        "PrimitiveString",
        "PrimitiveStringMultiline",
        "PrimitiveInt",
        "PrimitiveFloat",
        "PrimitiveBoolean",
        mapping=ComfyNodeMapping(
            role="primitive",
            studio_type="text",
            description="ComfyUI primitive value -> Studio text node",
            widget_names=("text",),
            input_aliases={"value": "text", "string": "text", "text": "text", "prompt": "text"},
            output_aliases={"STRING": "text", "text": "text", "value": "text", "string": "text"},
        ),
    )
    reg.register(
        "CLIPTextEncode",
        "CLIPTextEncodeFlux",
        "CLIPTextEncodeSDXL",
        "CLIPTextEncodeSDXLRefiner",
        "TextEncodeQwenImageEdit",
        "TextEncodeQwenImageEditPlus",
        "TextEncodeQwenImage21",
        "TextEncodeAceStepAudio",
        "TextEncodeAceStepAudio1.5",
        "TextEncodeAceMusicFlash",
        "Flux3LayoutPrompt",
        "WanVideoTextEncode",
        "WanVideoTextEncodeCached",
        "WanVideoTextEncodeSingle",
        "T5TextEncode",
        mapping=ComfyNodeMapping(
            role="text_encode",
            studio_type="text",
            description="ComfyUI prompt/text encoder -> Studio text node",
            widget_names=("text",),
            input_aliases={"text": "text", "prompt": "text", "positive_prompt": "text", "clip": "text"},
            output_aliases={"CONDITIONING": "text", "positive": "text", "text": "text"},
        ),
    )

    # 3. Media loader nodes.
    reg.register(
        "LoadImage",
        "LoadImageOutput",
        "VHS_LoadImages",
        "VHS_LoadImagesPath",
        mapping=ComfyNodeMapping(
            role="input_media",
            studio_type="input_image",
            description="ComfyUI image loader -> input_image",
            widget_names=("image", "upload"),
            input_aliases={"image": "image", "images": "image"},
            output_aliases={"IMAGE": "image", "images": "image"},
        ),
    )
    reg.register(
        "LoadImageMask",
        mapping=ComfyNodeMapping(
            role="input_media",
            studio_type="input_mask_image",
            description="ComfyUI mask loader -> input_mask_image",
            widget_names=("image", "channel"),
            input_aliases={"image": "image", "mask": "mask"},
            output_aliases={"MASK": "mask", "mask": "mask"},
        ),
    )
    reg.register(
        "VHS_LoadVideo",
        "VHS_LoadVideoPath",
        "LoadVideo",
        "LoadVideoFFmpeg",
        mapping=ComfyNodeMapping(
            role="input_media",
            studio_type="input_video",
            description="ComfyUI / VHS video loader -> input_video",
            widget_names=("video", "force_rate", "force_size", "frame_load_cap", "skip_first_frames", "select_every_nth"),
            input_aliases={"video": "video"},
            output_aliases={"VIDEO": "video", "IMAGE": "video", "video": "video"},
        ),
    )
    reg.register(
        "LoadAudio",
        "VHS_LoadAudio",
        "VHS_LoadAudioUpload",
        mapping=ComfyNodeMapping(
            role="input_media",
            studio_type="input_audio",
            description="ComfyUI / VHS audio loader -> input_audio",
            widget_names=("audio",),
            input_aliases={"audio": "audio"},
            output_aliases={"AUDIO": "audio", "audio": "audio"},
        ),
    )

    # 4. Model / LoRA / Model-patch loaders (folded into downstream generation node or lora_stack).
    reg.register(
        "CheckpointLoaderSimple",
        "CheckpointLoader",
        "ImageOnlyCheckpointLoader",
        "UNETLoader",
        "UnetLoaderGGUF",
        "WanVideoModelLoader",
        "DownloadAndLoadWan2GPModel",
        "DiffusionModelLoader",
        "DiffusersLoader",
        mapping=ComfyNodeMapping(
            role="model_loader",
            description="ComfyUI checkpoint/UNET/GGUF/Wan model loader -> resolved into downstream generation model_type",
            widget_names=("ckpt_name", "unet_name", "weight_dtype"),
            output_aliases={"MODEL": "model", "model": "model"},
        ),
    )
    reg.register(
        "CLIPLoader",
        "DualCLIPLoader",
        "CLIPLoaderGGUF",
        "DualCLIPLoaderGGUF",
        "VAELoader",
        "WanVideoVAELoader",
        "WanVideoTextEncoderLoader",
        "CLIPVisionLoader",
        "ModelPatchLoader",
        "ControlNetLoader",
        "DiffControlNetLoader",
        "LoadBackgroundRemovalModel",
        mapping=ComfyNodeMapping(
            role="aux_loader",
            description="ComfyUI auxiliary CLIP/VAE/ControlNet loader -> absorbed by WanGP generation runtime",
            widget_names=("clip_name", "vae_name"),
        ),
    )
    reg.register(
        "ModelSamplingAuraFlow",
        "ModelSamplingSD3",
        "ModelSamplingFlux",
        "ModelSamplingLTXV",
        "ModelSamplingDiscrete",
        "ModelSamplingContinuousEDM",
        "ModelSamplingContinuousV",
        "ModelSamplingStableCascade",
        "MiniMaxH3SigmaShift",
        "ModelNoiseScale",
        "RescaleCFG",
        "ModelComputeDtype",
        "ModelAttentionBackend",
        "CLIPSetLastLayer",
        "FluxGuidance",
        "FluxDisableGuidance",
        "VideoLinearCFGGuidance",
        "VideoTriangleCFGGuidance",
        "LoraLoaderBypass",
        "LoraLoaderBypassModelOnly",
        mapping=ComfyNodeMapping(
            role="model_passthrough",
            description="ComfyUI model sampling/shift/CFG patch -> passes model wire through and forwards shift/guidance hints",
            widget_names=("shift", "max_shift", "base_shift", "width", "guidance", "last_layer"),
            output_aliases={"MODEL": "model", "CONDITIONING": "model", "CLIP": "model"},
        ),
    )
    reg.register(
        "LoraLoader",
        "LoraLoaderModelOnly",
        "Power Lora Loader (rgthree)",
        "WanVideoLoraSelect",
        "WanVideoLoraBlockEdit",
        mapping=ComfyNodeMapping(
            role="lora_loader",
            studio_type="lora_stack",
            description="ComfyUI LoRA loader -> lora_stack config node",
            widget_names=("lora_name", "strength_model", "strength_clip"),
            output_aliases={"MODEL": "stack", "lora": "stack", "stack": "stack"},
        ),
    )

    # 5. Latent & conditioning encoder nodes (feed width/height/length & start/ref media into samplers).
    reg.register(
        "EmptyLatentImage",
        "EmptySD3LatentImage",
        "EmptyFlux2LatentImage",
        "EmptyHunyuanLatentVideo",
        "EmptyLTXVLatentVideo",
        "EmptyMiniMaxH3LatentAV",
        "EmptyAceStepLatentAudio",
        "EmptyAceStep15LatentAudio",
        "WanVideoEmptyEmbeds",
        "WanVideoImageToVideoEncode",
        "WanImageToVideo",
        "WanFunControlToVideo",
        "Wan22FunControlToVideo",
        "WanFirstLastFrameToVideo",
        "WanFunInpaintToVideo",
        "WanVaceToVideo",
        "WanCameraImageToVideo",
        "WanPhantomSubjectToVideo",
        "WanTrackToVideo",
        "WanSoundImageToVideo",
        "WanSoundImageToVideoExtend",
        "WanHuMoImageToVideo",
        "WanAnimateToVideo",
        "WanAnimate2ToVideo",
        "LTXVImgToVideo",
        "LTXVImgToVideoInplace",
        "MiniMaxH3ImageToVideo",
        "MiniMaxH3ReferenceToVideo",
        mapping=ComfyNodeMapping(
            role="latent_dims",
            studio_type="resolution_config",
            description="ComfyUI latent/conditioning encoder -> resolution_config (+ frame length / media passthrough)",
            widget_names=("width", "height", "length", "batch_size"),
            input_aliases={
                "width": "width",
                "height": "height",
                "vae": "image",
                "start_image": "image_start",
                "first_frame": "image_start",
                "end_image": "image_end",
                "last_frame": "image_end",
                "reference_image": "image_refs",
                "ref_images": "image_refs",
                "control_video": "video_control",
            },
        ),
    )

    # 6. Samplers (resolved with model/output context into generate_image / generate_video / edit_video / generate_audio).
    reg.register(
        "KSampler",
        "KSamplerAdvanced",
        "SamplerCustom",
        "SamplerCustomAdvanced",
        "SampleAceMusicFlash",
        "WanVideoSampler",
        "WanVideoAnimate",
        mapping=ComfyNodeMapping(
            role="sampler",
            description="ComfyUI sampler -> WanGP generation node (generate_image/generate_video/edit_video/generate_audio)",
            widget_names=("seed", "control_after_generate", "steps", "cfg", "sampler_name", "scheduler", "denoise"),
            input_aliases={
                "model": "model",
                "positive": "prompt",
                "negative": "negative_prompt",
                "latent_image": "latent",
                "image_embeds": "image_start",
                "start_image": "image_start",
                "image": "image_start",
                "samples": "samples",
                "text_embeds": "prompt",
            },
            output_aliases={"LATENT": "samples", "samples": "samples", "IMAGE": "output", "output": "output"},
        ),
    )

    # 7. Decode / Video assembly / Output sinks (annotate downstream generator + transparent passthrough).
    reg.register(
        "VAEDecode",
        "VAEDecodeTiled",
        "VAEDecodeAudio",
        "VAEDecodeAudioTiled",
        "WanVideoDecode",
        "LTXVSeparateAVLatent",
        mapping=ComfyNodeMapping(
            role="decode_passthrough",
            description="VAE decode -> absorbed by WanGP generation runtime",
            output_aliases={"IMAGE": "output", "image": "output", "AUDIO": "output"},
        ),
    )
    reg.register(
        "CreateVideo",
        mapping=ComfyNodeMapping(
            role="video_passthrough",
            description="ComfyUI CreateVideo(images, fps) -> forwards video output kind and fps to upstream sampler",
            widget_names=("fps",),
            input_aliases={"images": "media", "audio": "audio"},
            output_aliases={"VIDEO": "output"},
        ),
    )
    reg.register(
        "SaveImage",
        "PreviewImage",
        mapping=ComfyNodeMapping(
            role="output_sink",
            description="Image save node -> determines image output mode for upstream sampler",
            widget_names=("filename_prefix",),
            input_aliases={"images": "media", "image": "media"},
        ),
    )
    reg.register(
        "VHS_VideoCombine",
        "SaveVideo",
        "SaveWEBM",
        "SaveAnimatedWEBP",
        mapping=ComfyNodeMapping(
            role="output_sink",
            description="Video combine/save node -> determines video output mode and FPS for upstream sampler",
            widget_names=("frame_rate", "fps", "loop_count", "filename_prefix", "format", "pingpong", "save_output"),
            input_aliases={"images": "media", "video": "media", "audio": "audio"},
        ),
    )
    reg.register(
        "SaveAudio",
        "SaveAudioMP3",
        "SaveAudioFLAC",
        "SaveAudioOpus",
        "PreviewAudio",
        mapping=ComfyNodeMapping(
            role="output_sink",
            description="Audio save node -> determines audio output mode for upstream sampler",
            widget_names=("filename_prefix",),
            input_aliases={"audio": "media"},
        ),
    )

    # 8. Postprocessing, background removal, VHS / core Video utilities & native Studio V1 direct mappings.
    reg.register(
        "UpscaleModelLoader",
        mapping=ComfyNodeMapping(
            role="upscale_model_loader",
            description="ComfyUI upscale model loader -> supplies method to ImageUpscaleWithModel",
            widget_names=("model_name",),
            output_aliases={"UPSCALE_MODEL": "upscale_model"},
        ),
    )
    reg.register(
        "ImageUpscaleWithModel",
        "MiniMaxH3LatentUpscaleWithModel",
        mapping=ComfyNodeMapping(
            role="postprocess_spatial",
            studio_type="postprocess",
            description="ComfyUI model upscaler -> WanGP postprocess (spatial_upsampling)",
            input_aliases={"image": "media", "upscale_model": "upscale_model"},
            output_aliases={"IMAGE": "output", "output": "output"},
        ),
    )
    reg.register(
        "RemoveBackground",
        mapping=ComfyNodeMapping(
            role="bg_removal",
            studio_type="generate_image",
            description="ComfyUI RemoveBackground -> WanGP generate_image (fibo2_rmbg3)",
            input_aliases={"image": "image_start", "bg_removal_model": "model"},
            output_aliases={"IMAGE": "output", "output": "output"},
        ),
    )
    reg.register(
        "ImageScale",
        "ImageScaleBy",
        "ImageScaleToTotalPixels",
        "ImageScaleToMaxDimension",
        "FluxKontextImageScale",
        mapping=ComfyNodeMapping(
            role="ffmpeg_resize",
            studio_type="ffmpeg_resize",
            description="ComfyUI image resize -> ffmpeg_resize / spatial_upsampling",
            widget_names=("upscale_method", "width", "height", "crop", "scale_by", "megapixels"),
            input_aliases={"image": "video", "images": "video"},
            output_aliases={"IMAGE": "output", "output": "output"},
        ),
    )
    reg.register(
        "RIFE VFI",
        "FILM VFI",
        mapping=ComfyNodeMapping(
            role="postprocess_temporal",
            studio_type="postprocess",
            description="ComfyUI frame interpolation -> WanGP postprocess (temporal_upsampling)",
            widget_names=("ckpt_name", "clear_cache_after_n_frames", "multiplier", "fast_mode", "ensemble", "scale_factor"),
            input_aliases={"frames": "media", "video": "media"},
            output_aliases={"IMAGE": "output", "output": "output"},
        ),
    )
    reg.register(
        "VHS_VideoInfo",
        "VHS_VideoInfoLoaded",
        "GetVideoComponents",
        mapping=ComfyNodeMapping(
            role="direct",
            studio_type="video_probe",
            description="ComfyUI / VHS video probe -> video_probe",
            input_aliases={"video": "video", "frames": "video"},
            output_aliases={"fps🟦": "text", "frame_count🟦": "metadata", "duration🟦": "text", "width🟦": "text", "height🟦": "text"},
        ),
    )
    reg.register(
        "ImageFromBatch",
        "GetImageRangeFromBatch",
        "VHS_SelectImages",
        mapping=ComfyNodeMapping(
            role="direct",
            studio_type="extract_frame",
            description="ComfyUI frame selection -> extract_frame",
            widget_names=("batch_index", "length", "indexes"),
            input_aliases={"image": "video", "images": "video", "video": "video"},
            output_aliases={"IMAGE": "image", "image": "image"},
        ),
    )
    reg.register(
        "ImageBatch",
        "VHS_ImagesToVideo",
        mapping=ComfyNodeMapping(
            role="direct",
            studio_type="image_sequence",
            description="ComfyUI image batch -> image_sequence",
            input_aliases={"image1": "images", "image2": "images", "images": "images"},
            output_aliases={"IMAGE": "video", "video": "video"},
        ),
    )
    reg.register(
        "VHS_TrimVideo",
        "VideoTrim",
        "Video Slice",
        "TrimVideoLatent",
        mapping=ComfyNodeMapping(
            role="direct",
            studio_type="ffmpeg_trim",
            description="ComfyUI / VHS video trim -> ffmpeg_trim",
            widget_names=("start", "duration", "start_time", "end_time"),
            input_aliases={"video": "video", "images": "video"},
            output_aliases={"VIDEO": "output", "video": "output"},
        ),
    )
    reg.register(
        "VHS_ConcatVideos",
        "ConcatVideos",
        "ConcatenateVideo",
        mapping=ComfyNodeMapping(
            role="direct",
            studio_type="ffmpeg_concat",
            description="ComfyUI / VHS video concat -> ffmpeg_concat",
            input_aliases={"video1": "videos", "video2": "videos", "videos": "videos"},
            output_aliases={"VIDEO": "output", "video": "output"},
        ),
    )
    reg.register(
        "VHS_MuxAudio",
        "VideoAudioCombine",
        mapping=ComfyNodeMapping(
            role="direct",
            studio_type="ffmpeg_mux_audio",
            description="VHS audio mux -> ffmpeg_mux_audio",
            input_aliases={"video": "video", "images": "video", "audio": "audio"},
            output_aliases={"VIDEO": "output", "video": "output"},
        ),
    )

    # 9. Direct Studio V1 native node types (pass-through for Studio-authored / ComfyUI-exported graphs).
    for native_type in sorted(V1_NODE_TYPES):
        if reg.get(native_type) is None:
            reg.register(
                native_type,
                mapping=ComfyNodeMapping(
                    role="direct",
                    studio_type=native_type,
                    description=f"Direct Studio native node '{native_type}'",
                ),
            )

    return reg


DEFAULT_COMFY_REGISTRY = _build_default_registry()


def register_comfy_mapping(*class_types: str, mapping: ComfyNodeMapping) -> None:
    """Register additional ComfyUI class_type mappings at runtime."""
    DEFAULT_COMFY_REGISTRY.register(*class_types, mapping=mapping)


def extract_widget_dict(spec: dict[str, Any], mapping: ComfyNodeMapping | None) -> dict[str, Any]:
    """Extract named widget values from a ComfyUI UI node's ``widgets_values`` list."""
    widgets = spec.get("widgets_values")
    if isinstance(widgets, dict):
        return copy.deepcopy(widgets)
    if not isinstance(widgets, list) or not widgets:
        return {}
    props = spec.get("properties") if isinstance(spec.get("properties"), dict) else {}
    if isinstance(props.get("studio_params"), dict):
        return {}
    names = list(mapping.widget_names) if mapping and mapping.widget_names else []
    out: dict[str, Any] = {}
    for idx, val in enumerate(widgets):
        if idx < len(names):
            out[names[idx]] = copy.deepcopy(val)
        else:
            out[f"widget_{idx}"] = copy.deepcopy(val)
    return out


def extract_io_names(spec: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Return (input_names, output_names) declared in ComfyUI UI node metadata."""
    in_names: list[str] = []
    out_names: list[str] = []
    for item in spec.get("inputs") or []:
        if isinstance(item, dict) and item.get("name"):
            in_names.append(str(item["name"]))
    for item in spec.get("outputs") or []:
        if isinstance(item, dict) and item.get("name"):
            out_names.append(str(item["name"]))
    return in_names, out_names


_FAMILY_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("flux3_klein", ("flux3", "flux-3", "flux_3")),
    ("flux2_klein_4b", ("flux2_klein", "flux2-klein", "flux_2_klein")),
    ("flux2_dev", ("flux2_dev", "flux2-dev", "flux_2_dev")),
    ("flux_dev", ("flux1-dev", "flux_dev", "flux-dev")),
    ("flux_dev_kontext", ("kontext",)),
    ("qwen_image_21_turbo_7B", ("qwen_image_21", "qwen-image-2.1", "qwen21", "qwen_image_edit")),
    ("qwen_image", ("qwen_image", "qwen-image")),
    ("ltx2_25_22B_distilled", ("ltx-2.5", "ltx2_25", "ltx2.5", "ltx-2.3", "ltx2")),
    ("minimax_h3_fl2va_pruned", ("minimax_h3", "minimax-h3", "h3_fl2va", "h3_ref2va")),
    ("vace_14B", ("vace",)),
    ("wan2_1_14B_i2v_480p", ("wan2.1", "wan2_1", "wan2.2", "wan2_2", "wan_2.1", "wan_2.2", "wan_i2v")),
    ("z_image", ("z_image", "z-image")),
    ("ace_step_v1_5_xl", ("ace_step", "ace-step", "ace_music", "ace-music")),
]


def infer_wan2gp_model_type(
    hint: str | None,
    target_kind: str,
    model_defs: dict[str, dict[str, Any]] | None = None,
) -> str:
    """Resolve a ComfyUI checkpoint/model hint into a WanGP ``model_type`` when possible."""
    clean_hint = str(hint or "").strip()
    if clean_hint:
        stem = re.sub(r"\.(safetensors|ckpt|pt|pth|gguf|bin)$", "", clean_hint, flags=re.I)
        if model_defs and stem in model_defs:
            return stem
        lower = stem.lower()
        if model_defs:
            for mt in model_defs:
                if mt.lower() == lower:
                    return mt
            for mt, md in model_defs.items():
                hay = " ".join(
                    str(x or "")
                    for x in (
                        mt,
                        md.get("name"),
                        md.get("architecture"),
                        (md.get("metadata") or {}).get("family") if isinstance(md.get("metadata"), dict) else "",
                    )
                ).lower()
                if lower in hay:
                    outs = (md.get("metadata") or {}).get("main_output") if isinstance(md.get("metadata"), dict) else None
                    if not outs or target_kind in outs:
                        return mt
        for preferred, tokens in _FAMILY_HINTS:
            if any(tok in lower for tok in tokens):
                if model_defs:
                    if preferred in model_defs:
                        return preferred
                    prefix = preferred.split("_")[0]
                    for mt, md in model_defs.items():
                        outs = (md.get("metadata") or {}).get("main_output") if isinstance(md.get("metadata"), dict) else None
                        if prefix in mt.lower() and (not outs or target_kind in outs):
                            return mt
                return preferred
    if model_defs:
        for mt, md in model_defs.items():
            outs = (md.get("metadata") or {}).get("main_output") if isinstance(md.get("metadata"), dict) else None
            if isinstance(outs, list) and target_kind in outs:
                return mt
        for mt in model_defs:
            return mt
    return ""


def infer_upscale_method(model_name: str | None) -> str:
    """Map a ComfyUI UpscaleModelLoader filename to a WanGP spatial_upsampling processor id (scale-free)."""
    text = str(model_name or "").strip().lower()
    if "seedvr2" in text:
        return "seedvr2"
    if "flashvsr" in text or "taomate" in text:
        return "flashvsr"
    if "relayvsr" in text:
        return "relayvsr"
    if "dlss" in text:
        return "dlss5"
    if "pid" in text:
        return "flux_pid(1.5)"
    if "ltx" in text:
        return "ltx25"
    return "lanczos"


def map_sampler_name(raw_solver: Any) -> str | None:
    """Map ComfyUI sampler_name to WanGP sample_solver when directly recognized."""
    text = str(raw_solver or "").strip().lower()
    if not text:
        return None
    if "euler" in text and "ancestral" not in text:
        return "euler"
    if "dpmpp_2m" in text or "unipc" in text:
        return "unipc"
    return None
