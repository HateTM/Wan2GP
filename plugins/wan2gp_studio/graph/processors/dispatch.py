# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Turn a resolved ``postprocess`` node into a WanGPSession media or audio post-processing job.

The task keys mirror WanGP's own ``wangp_postprocess``: the value of a spatial or temporal processor
(``seedvr2*4``) with its other parameters in the slot dictionary, an audio processor by method id.
"""
from __future__ import annotations

from typing import Any

from .params import MULTIPLIER, SOURCE_KEYS, ResolvedPostprocess

#: Setting holding the declared parameters of each media slot.
SLOT_SETTINGS = {
    "spatial_upsampling": "spatial_postprocessing_parameters",
    "temporal_upsampling": "temporal_postprocessing_parameters",
}
#: Parameters of a media slot that are task settings rather than slot values.
MEDIA_TASK_PARAMETERS = frozenset({MULTIPLIER, "seed"})
IMAGE_PARAMETERS_SETTING = "postprocessing_reference_images"
AUDIO_PARAMETER_SETTINGS = {
    "soundtrack": {"prompt": "postprocess_audio_prompt", "negative_prompt": "postprocess_audio_neg_prompt"},
    "voice_replacement": {"voice_sample": "replace_voice_sample", "voice_sample2": "replace_voice_sample2"},
    "audio_edit": {"voice_sample": "replace_voice_sample", "voice_sample2": "replace_voice_sample2"},
}


def postprocess_source(params: dict[str, Any], inputs: dict[str, list[Any]]) -> str:
    """The file the node processes: the connected ``media`` input, else one of the source path params."""
    connected = [value for value in inputs.get("media") or [] if value not in (None, "")]
    if connected:
        return str(connected[-1])
    return str(next((params[key] for key in SOURCE_KEYS if isinstance(params.get(key), str) and params[key].strip()), "")).strip()


def _descriptor(process: dict[str, Any] | None, name: str) -> dict[str, Any]:
    return next((p for p in (process or {}).get("parameters") or [] if p.get("name") == name), {})


def _media_request(resolved: ResolvedPostprocess, source: str, references: list[str]) -> tuple[str, dict[str, Any]]:
    images = [name for name in resolved.parameters if _descriptor(resolved.process, name).get("type") == "array"]
    request: dict[str, Any] = {"media_source": source, resolved.process_type: resolved.value}
    if resolved.legacy:
        # Unknown to the catalog (headless): the node's extras stay task settings, as before the catalog.
        request.update((name, value) for name, value in resolved.parameters.items() if name != MULTIPLIER)
    else:
        request[SLOT_SETTINGS[resolved.process_type]] = {
            name: value for name, value in resolved.parameters.items()
            if name not in MEDIA_TASK_PARAMETERS and name not in images
        }
        seed = resolved.parameters.get("seed")
        if isinstance(seed, int) and not isinstance(seed, bool):
            request["seed"] = seed
    # WanGP reads reference images only for a processor that declares an images parameter. Wired images come
    # first, then the ones typed as a parameter; a file is passed once.
    typed = [path for name in images for path in (resolved.parameters.get(name) or [])]
    image_files = list(dict.fromkeys(str(path) for path in [*references, *typed] if path)) if images or resolved.legacy else []
    if image_files:
        request[IMAGE_PARAMETERS_SETTING] = image_files
    request["return_media"] = True
    return "submit_media_postprocessing", request


def _seed(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else -1


def _audio_request(resolved: ResolvedPostprocess, source: str, audio: str | None) -> tuple[str, dict[str, Any]]:
    values = resolved.parameters
    process_type = resolved.process_type
    if process_type == "soundtrack":
        method = "submit_audio_remux"
        request: dict[str, Any] = {
            "video_source": source,
            "postprocess_audio": resolved.process_id,
            "audio_source": audio or values.get("audio_source") or None,
            "postprocess_audio_prompt": str(values.get("prompt") or ""),
            "postprocess_audio_neg_prompt": str(values.get("negative_prompt") or ""),
            "seed": _seed(values.get("seed")),
        }
    elif process_type == "voice_replacement":
        method = "submit_audio_remux"
        request = {"video_source": source, "postprocess_audio": resolved.process_id}
    else:
        method = "submit_audio_postprocessing"
        request = {"audio_source": source, "postprocess_audio": resolved.process_id}
    if process_type != "soundtrack":
        request["replace_voice_sample"] = values.get("voice_sample") or None
        request["replace_voice_sample2"] = values.get("voice_sample2") or None
    # Further declared parameters are task settings under the keyword the processor reads.
    request.update(
        (str(_descriptor(resolved.process, name).get("setting") or name), value)
        for name, value in values.items()
        if name not in AUDIO_PARAMETER_SETTINGS[process_type]
    )
    request["return_media"] = True
    return method, request


def postprocess_request(
    resolved: ResolvedPostprocess,
    *,
    source: str,
    audio: str | None = None,
    references: list[str] | tuple[str, ...] = (),
) -> tuple[str, dict[str, Any]]:
    """``(WanGPSession method, keyword arguments)`` running the resolved node on ``source``."""
    if resolved.process_type in SLOT_SETTINGS:
        return _media_request(resolved, source, [str(path) for path in references if path])
    return _audio_request(resolved, source, audio)


def submit_postprocess(
    session: Any,
    resolved: ResolvedPostprocess,
    *,
    source: str,
    audio: str | None = None,
    references: list[str] | tuple[str, ...] = (),
) -> Any:
    """Queue the node's work on the running WanGP session; returns its job."""
    method, request = postprocess_request(resolved, source=source, audio=audio, references=references)
    submit = getattr(session, method, None)
    if not callable(submit):
        raise RuntimeError(f"The WanGP session does not support {method}().")
    return submit(**request)
