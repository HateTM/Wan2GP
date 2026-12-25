"""Allowed 3D Pose & Camera application targets per WanGP model.

Audit summary (wgp.py / preprocessing/processors.py / model handlers):

- ``wgp.py:8124-8129``: an ``image_guide`` PIL image is assigned straight to
  ``video_guide`` before guide preprocessing runs.
- ``wgp.py:9007-9047``: ``skip_video_guide_preprocess`` (bool True) bypasses the
  whole preprocessing block (models read raw video themselves — never pose
  maps). Otherwise ``filter_letters(video_prompt_type, "OPEDSLCMU")`` picks a
  preprocessor: ``P`` runs DWPose and ``D`` runs a depth extractor again, which
  would destroy a ready-made skeleton or depth map. ``model_def["custom_preprocessor"]``
  (Scail / Scail2 / Steadydancer) likewise re-extracts pose from raw frames.
- ``V`` is NOT in ``video_guide_processes`` (``OPEDSLCMU``), so a bare ``"V"``
  ``video_prompt_type`` yields ``preprocess_type = "raw"``, and
  ``preprocessing/processors.py:102-103`` maps ``"raw"`` to ``lambda img: img``
  (identity passthrough, resize only). ``guide_preprocessing.labels["V"]``
  confirms the mode is declared as a direct control input ("Control Image",
  "Use Control Image Unchanged", "Use Vace raw format", ...).
- ``image_start`` is consumed by ``image_prompt_types_allowed`` containing ``"S"``
  (``metadata.media_inputs.image.start``), and ``image_refs`` by
  ``image_ref_choices`` with an ``"I"`` value (``metadata.media_inputs.image.reference``).
"""

from __future__ import annotations

from typing import Any

VIDEO_GUIDE_PROCESS_LETTERS = frozenset("OPEDSLCMU")
ALL_MAP_KINDS = ["shaded", "pose", "depth", "silhouette"]
REFERENCE_MAP_KINDS = ["shaded", "pose", "silhouette"]

START_IMAGE_NOTE = (
    "Applied as the start frame (image_start). Use the shaded mannequin for an initial frame "
    "or a depth/pose/silhouette map when the model is trained on structural conditioning."
)
REFERENCE_IMAGE_NOTE = (
    "Appended to reference images (image_refs) without replacing existing references. "
    "Best with the shaded mannequin or silhouette; pose-line maps work for pose-conditioned refs."
)
RAW_CONTROL_NOTE = (
    "Applied as Control Image (image_guide, video_prompt_type 'V' raw format): the core resizes "
    "and passes the rendered PNG straight to the model without re-running DWPose or depth extraction. "
    "For pose maps, use the OpenPose COCO palette."
)
NO_CONTROL_REASON_DEFAULT = (
    "Control via guide preprocessing is unavailable: this model re-extracts pose/depth from guide frames "
    "or only offers video preprocessing modes, so a ready-made pose/depth map in image_guide would be "
    "processed a second time. Use image_start or reference images instead."
)


def _choice_values(definition: Any) -> list[str]:
    if not isinstance(definition, dict):
        return []
    values: list[str] = []
    for choice in definition.get("choices", ()) or ():
        value = choice[1] if isinstance(choice, (list, tuple)) and len(choice) > 1 else choice
        text = str(value or "")
        if text not in values:
            values.append(text)
    for value in definition.get("selection", ()) or ():
        text = str(value or "")
        if text not in values:
            values.append(text)
    return values


def _as_bool_flag(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def patch_video_prompt_type(current: Any, raw_control: str = "V") -> str:
    """Replace guide-process letters (OPEDSLCMU) with raw_control, keeping modifiers."""
    text = str(current or "")
    kept = []
    for ch in text:
        if ch in VIDEO_GUIDE_PROCESS_LETTERS or ch == raw_control:
            continue
        kept.append(ch)
    return raw_control + "".join(kept)


def pose_targets_for_model(model_def: dict[str, Any], metadata: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if not isinstance(model_def, dict):
        return []
    meta = metadata if isinstance(metadata, dict) else {}
    media_inputs = meta.get("media_inputs") if isinstance(meta.get("media_inputs"), dict) else {}
    image_meta = media_inputs.get("image") if isinstance(media_inputs.get("image"), dict) else {}

    image_prompt_allowed = str(model_def.get("image_prompt_types_allowed") or "")
    supports_start = (
        bool(image_meta.get("start"))
        or "S" in image_prompt_allowed
        or bool(model_def.get("end_frames_always_enabled", False)) and "S" in image_prompt_allowed
    )
    ref_values = _choice_values(model_def.get("image_ref_choices"))
    i_values = [value for value in ref_values if "I" in value]
    supports_refs = bool(image_meta.get("reference")) or bool(i_values)
    ref_patch = next((v for v in i_values if v == "I"), "") or (i_values[0] if i_values else "")

    targets: list[dict[str, Any]] = []
    if supports_start:
        targets.append({
            "applyMode": "image_start",
            "target_key": "image_start",
            "video_prompt_type_patch": "",
            "video_prompt_type_add": "",
            "map_kinds": list(ALL_MAP_KINDS),
            "label": "Start frame (image_start)",
            "note": START_IMAGE_NOTE,
        })
    if supports_refs:
        targets.append({
            "applyMode": "image_refs",
            "target_key": "image_refs",
            "video_prompt_type_patch": ref_patch,
            "video_prompt_type_add": ref_patch,
            "map_kinds": list(REFERENCE_MAP_KINDS),
            "label": "Reference images (image_refs)",
            "note": REFERENCE_IMAGE_NOTE,
        })

    guide_pre = model_def.get("guide_preprocessing")
    guide_selection = [str(v or "") for v in (guide_pre.get("selection", ()) if isinstance(guide_pre, dict) else ()) or ()]
    skip_preprocess = model_def.get("skip_video_guide_preprocess", False)
    # String values (e.g. "1") mean letter-gated skip in wgp.py; treat any non-empty
    # declaration conservatively as unsafe for ready-made pose maps.
    skips_guide_block = bool(skip_preprocess)
    raw_control_supported = (
        "V" in guide_selection
        and not model_def.get("custom_preprocessor")
        and not model_def.get("reference_video_enabled", False)
        and not model_def.get("preprocess_all", False)
        and not skips_guide_block
    )
    if raw_control_supported:
        label_v = str((guide_pre.get("labels") or {}).get("V") or "Control Image") if isinstance(guide_pre, dict) else "Control Image"
        targets.append({
            "applyMode": "image_guide",
            "target_key": "image_guide",
            "video_prompt_type_patch": "V",
            "video_prompt_type_add": "",
            "video_prompt_type_set": True,
            "replace_process_letters": "".join(sorted(VIDEO_GUIDE_PROCESS_LETTERS)),
            "map_kinds": list(ALL_MAP_KINDS),
            "label": f"Control image / {label_v} (image_guide)",
            "note": RAW_CONTROL_NOTE,
        })
    return targets


def pose_control_note_for_model(model_def: dict[str, Any], targets: list[dict[str, Any]] | None = None) -> str:
    items = targets if targets is not None else pose_targets_for_model(model_def)
    if any(item.get("applyMode") == "image_guide" for item in items):
        return ""
    if not isinstance(model_def, dict):
        return NO_CONTROL_REASON_DEFAULT
    skip_value = model_def.get("skip_video_guide_preprocess", False)
    if bool(skip_value):
        return (
            "Control via guide preprocessing is unavailable: this model sets "
            "skip_video_guide_preprocess and reads the source video itself instead of a precomputed map."
        )
    if model_def.get("custom_preprocessor"):
        return (
            f"Control via guide preprocessing is unavailable: this model uses custom preprocessor "
            f"'{model_def.get('custom_preprocessor')}' which re-extracts 3D pose from raw frames."
        )
    return NO_CONTROL_REASON_DEFAULT
