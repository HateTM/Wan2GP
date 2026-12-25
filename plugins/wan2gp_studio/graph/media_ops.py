"""Non-ML media operations for Studio native graph nodes via WanGP's ffmpeg/ffprobe.

Uses WanGP core binary resolution (``shared.utils.video_decode.resolve_media_binary``),
never a hardcoded binary path.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any


def _binary(name: str) -> str | None:
    from shared.utils.video_decode import resolve_media_binary

    return resolve_media_binary(name)


def _run(command: list[str], cancel_check=None) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, Any] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "stdin": subprocess.DEVNULL,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    process = subprocess.Popen(command, **kwargs)
    while True:
        if cancel_check and cancel_check():
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
            process.communicate()
            raise InterruptedError("FFmpeg operation cancelled.")
        try:
            stdout, stderr = process.communicate(timeout=0.1)
            break
        except subprocess.TimeoutExpired:
            time.sleep(0.02)
    result = subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg command failed.").strip())
    return result


def probe(path: str | os.PathLike[str]) -> dict[str, Any]:
    ffprobe = _binary("ffprobe")
    if not ffprobe:
        raise RuntimeError("Wan2GP ffprobe binary was not found.")
    result = _run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", os.fspath(path)])
    payload = json.loads(result.stdout or "{}")
    streams = list(payload.get("streams") or [])
    return {
        "path": os.fspath(path),
        "streams": streams,
        "format": payload.get("format") or {},
        "has_video": any(item.get("codec_type") == "video" for item in streams),
        "has_audio": any(item.get("codec_type") == "audio" for item in streams),
    }


def _ffmpeg_run(args: list[str], output: Path, cancel_check=None) -> str:
    ffmpeg = _binary("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Wan2GP ffmpeg binary was not found.")
    output.parent.mkdir(parents=True, exist_ok=True)
    _run([ffmpeg, "-y", "-v", "error", *args], cancel_check=cancel_check)
    if not output.is_file():
        raise RuntimeError(f"FFmpeg did not produce expected output file: {output}")
    return str(output)


def extract_last_frame(video_path: str, output: Path, cancel_check=None) -> str:
    return _ffmpeg_run(
        ["-sseof", "-1", "-i", video_path, "-update", "1", "-frames:v", "1", str(output)],
        output,
        cancel_check,
    )


def extract_frame(video_path: str, frame: int, output: Path, cancel_check=None) -> str:
    target_index = max(0, int(frame) - 1)
    return _ffmpeg_run(
        ["-i", video_path, "-vf", f"select=eq(n\\,{target_index})", "-vsync", "0", "-frames:v", "1", str(output)],
        output,
        cancel_check,
    )


def trim(video_path: str, start: float, duration: float, output: Path, cancel_check=None) -> str:
    args = ["-ss", str(max(0.0, float(start))), "-i", video_path]
    if duration and float(duration) > 0:
        args += ["-t", str(float(duration))]
    args += ["-c:v", "libx264", "-c:a", "aac", str(output)]
    return _ffmpeg_run(args, output, cancel_check)


def concat(videos: list[str], output: Path, cancel_check=None) -> str:
    files = [str(v) for v in videos if str(v or "").strip()]
    if len(files) < 1:
        raise ValueError("ffmpeg_concat needs at least one input video.")
    if len(files) == 1:
        return _ffmpeg_run(["-i", files[0], "-c", "copy", str(output)], output, cancel_check)
    list_file = output.with_suffix(".concat.txt")
    list_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        list_file.write_text("".join(f"file '{Path(p).resolve().as_posix()}'\n" for p in files), encoding="utf-8")
        return _ffmpeg_run(["-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(output)], output, cancel_check)
    finally:
        try:
            list_file.unlink()
        except OSError:
            pass


def mux_audio(video_path: str, audio_path: str, output: Path, cancel_check=None) -> str:
    return _ffmpeg_run(
        ["-i", video_path, "-i", audio_path, "-c:v", "copy", "-c:a", "aac", "-shortest", str(output)],
        output,
        cancel_check,
    )


def remove_audio(video_path: str, output: Path, cancel_check=None) -> str:
    return _ffmpeg_run(["-i", video_path, "-an", "-c:v", "copy", str(output)], output, cancel_check)


def resize(video_path: str, width: int, height: int, output: Path, cancel_check=None) -> str:
    return _ffmpeg_run(
        ["-i", video_path, "-vf", f"scale={int(width)}:{int(height)}", "-c:v", "libx264", "-c:a", "aac", str(output)],
        output,
        cancel_check,
    )


def fps(video_path: str, value: float, output: Path, cancel_check=None) -> str:
    return _ffmpeg_run(
        ["-i", video_path, "-r", str(float(value)), "-c:v", "libx264", "-c:a", "copy", str(output)],
        output,
        cancel_check,
    )
