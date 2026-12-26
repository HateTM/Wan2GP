# Copyright (c) 2026 WanGP Cockpit contributors - part of WanGP, WanGP Community License 2.0 (see LICENSE.txt)
"""Media classification, filename parsing, lightweight fact probing, and shared thumbnails."""
from __future__ import annotations

import hashlib
import json
import os
import zipfile
from typing import Any

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aac"}
MESH_EXTENSIONS = {".glb", ".ply"}
WORLD_EXTENSIONS = {".wgpworld"}
APP_EXTENSIONS = {".wgpapp"}

#: Directory names never scanned: caches, archives, temporary folders, thumbnails.
SKIPPED_DIRECTORIES = {"_tmp", "archives", "__pycache__", ".wanflow-cache"}

SORT_MODES = {"date_desc", "date_asc", "name_asc", "name_desc", "size_desc", "size_asc"}


def media_kind(filename: str) -> str | None:
    """Return ``image``/``video``/``audio``/``3d``/``world``/``app`` or None."""
    suffix = os.path.splitext(filename)[1].lower()
    if suffix in IMAGE_EXTENSIONS:
        return "image"
    if suffix in VIDEO_EXTENSIONS:
        return "video"
    if suffix in AUDIO_EXTENSIONS:
        return "audio"
    if suffix in WORLD_EXTENSIONS:
        return "world"
    if suffix in MESH_EXTENSIONS:
        return "3d"
    if suffix in APP_EXTENSIONS:
        return "app"
    return None


def media_id_for(path: str) -> str:
    """Stable id of a media file: short sha1 of its normalized absolute path."""
    digest = hashlib.sha1(os.path.normcase(os.path.abspath(path)).encode("utf-8")).hexdigest()
    return digest[:16]


def parse_filename(name: str) -> dict[str, Any]:
    """Extract the seed and the prompt hint from WanGP's default file name pattern."""
    stem = os.path.splitext(name)[0]
    seed = None
    prompt = stem
    if "_seed" in stem:
        _head, tail = stem.split("_seed", 1)
        digits = ""
        for char in tail:
            if char.isdigit():
                digits += char
            else:
                break
        if digits:
            seed = int(digits)
            remainder = tail[len(digits):].lstrip("_- ")
            if remainder:
                prompt = remainder
    return {"seed": seed, "prompt_hint": prompt[:240]}


def _image_facts(path: str) -> dict[str, Any]:
    from PIL import Image

    with Image.open(path) as image:
        return {"width": image.width, "height": image.height, "format": image.format}


def _video_facts(path: str) -> dict[str, Any]:
    facts: dict[str, Any] = {}
    try:
        from mutagen.mp4 import MP4

        info = MP4(path).info
        facts["duration"] = round(float(info.length), 3)
        width = getattr(info, "width", None)
        height = getattr(info, "height", None)
        if width and height:
            facts.update({"width": width, "height": height})
        return facts
    except Exception:
        pass
    try:
        from mutagen import File as MutagenFile

        info = MutagenFile(path).info
        length = getattr(info, "length", None)
        if length:
            facts["duration"] = round(float(length), 3)
        width = getattr(info, "width", None)
        height = getattr(info, "height", None)
        if width and height:
            facts.update({"width": width, "height": height})
    except Exception:
        pass
    return facts


def _audio_facts(path: str) -> dict[str, Any]:
    facts: dict[str, Any] = {}
    try:
        from mutagen import File as MutagenFile

        info = MutagenFile(path).info
        length = getattr(info, "length", None)
        if length:
            facts["duration"] = round(float(length), 3)
        bitrate = getattr(info, "bitrate", None)
        if bitrate:
            facts["bitrate"] = int(bitrate)
        sample_rate = getattr(info, "sample_rate", None)
        if sample_rate:
            facts["sample_rate"] = int(sample_rate)
    except Exception:
        pass
    return facts


def _world_facts(path: str) -> dict[str, Any]:
    """Read the world manifest and the sibling video link from the zip header."""
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read("manifest.json"))
    except Exception:
        return {}
    frames = sum(int(segment.get("video_frames") or 0) for segment in manifest.get("segments") or [])
    fps = manifest.get("fps") or 0
    facts = {
        "model_type": manifest.get("model_type"),
        "resolution": f"{manifest.get('width')}x{manifest.get('height')}",
        "fps": fps,
        "segment_count": len(manifest.get("segments") or []),
    }
    if fps:
        facts["duration"] = round(frames / fps, 3)
    video = os.path.splitext(path)[0] + ".mp4"
    if os.path.isfile(video):
        facts["video_filename"] = os.path.basename(video)
    return facts


def thumbnail_bytes(path: str) -> bytes | None:
    """Small JPEG preview from the shared Deepy thumbnail engine (lazy import)."""
    if media_kind(path) == "audio":
        return None
    from shared.deepy.thumbnails import thumbnail

    return thumbnail(path)
