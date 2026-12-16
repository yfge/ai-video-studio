"""FFmpeg helpers for render video composition."""

from __future__ import annotations

import os
import subprocess
import tempfile
from typing import List

from app.core.logging import get_logger

logger = get_logger()

# Allow media containers only, never playlists, pseudo-protocols or network reads.
MEDIA_INPUT = [
    "-protocol_whitelist",
    "file",
    "-format_whitelist",
    "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,wav,mp3,aac,flac,ogg",
]


def trim_clip_to_duration(
    input_path: str,
    output_path: str,
    target_duration: float,
) -> bool:
    """Trim or pad video clip to target duration using ffmpeg."""
    probe_cmd = [
        "ffprobe",
        "-v",
        "error",
        *MEDIA_INPUT,
        "-show_entries",
        "format=duration",
        "-of",
        "csv=p=0",
        input_path,
    ]
    try:
        result = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=30)
        actual_duration = float(result.stdout.strip())
    except Exception as exc:
        logger.warning("Could not probe duration: %s, using target", exc)
        actual_duration = target_duration

    if abs(actual_duration - target_duration) < 0.1:
        os.rename(input_path, output_path)
        return True

    cmd = ["ffmpeg", "-y", *MEDIA_INPUT, "-i", input_path]
    if actual_duration > target_duration:
        cmd.extend(["-t", str(target_duration), "-c", "copy"])
    else:
        pad_duration = target_duration - actual_duration
        cmd.extend(["-vf", f"tpad=stop_mode=clone:stop_duration={pad_duration}"])
        cmd.extend(["-c:v", "libx264", "-preset", "fast", "-c:a", "copy"])
    cmd.append(output_path)
    try:
        subprocess.run(cmd, capture_output=True, timeout=120, check=True)
        return True
    except subprocess.CalledProcessError as exc:
        logger.error("FFmpeg trim failed: %s", exc.stderr)
        return False


def create_concat_file(clip_paths: List[str], concat_file_path: str) -> None:
    """Create ffmpeg concat demuxer file."""
    with open(concat_file_path, "w") as file:
        for path in clip_paths:
            escaped = path.replace("'", "'\\''")
            file.write(f"file '{escaped}'\n")


def concat_videos_ffmpeg(
    clip_paths: List[str],
    output_path: str,
    keep_audio: bool = True,
) -> bool:
    """Concatenate videos using ffmpeg concat demuxer."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as file:
        concat_file = file.name
        create_concat_file(clip_paths, concat_file)

    try:
        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_file]
        if keep_audio and all(p.endswith(".mov") for p in clip_paths):
            # Edit masters use PCM to avoid an AAC encoder delay at every cut.
            cmd.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "256k"])
        else:
            cmd.extend(["-c", "copy"] if keep_audio else ["-c:v", "copy", "-an"])
        cmd.extend(["-map_metadata", "-1", "-map_chapters", "-1"])
        cmd.append(output_path)
        subprocess.run(cmd, capture_output=True, timeout=600, check=True)
        return True
    except subprocess.CalledProcessError as exc:
        logger.error("FFmpeg concat failed: %s", exc.stderr)
        return False
    finally:
        if os.path.exists(concat_file):
            os.unlink(concat_file)


def replace_audio(
    video_path: str,
    audio_path: str,
    output_path: str,
) -> bool:
    """Replace video audio track with external audio and keep video duration."""
    cmd = ["ffmpeg", "-y", "-i", video_path, *MEDIA_INPUT, "-i", audio_path]
    cmd.extend(["-map_metadata", "-1", "-map_chapters", "-1", "-c:v", "copy"])
    cmd.extend(["-filter_complex", "[1:a]apad[a]", "-map", "0:v:0", "-map", "[a]"])
    cmd.extend(["-c:a", "aac", "-b:a", "256k", "-shortest", output_path])

    try:
        subprocess.run(cmd, capture_output=True, timeout=600, check=True)
        return True
    except subprocess.CalledProcessError as exc:
        logger.error("FFmpeg audio replace failed: %s", exc.stderr)
        return False


def compose_audio_segments_ffmpeg(
    segment_paths: list[str],
    start_seconds: list[float],
    duration_seconds: list[float],
    output_path: str,
) -> bool:
    """Compose audio segments on a shared timeline."""
    if not segment_paths or not (
        len(segment_paths) == len(start_seconds) == len(duration_seconds)
    ):
        return False
    cmd = ["ffmpeg", "-y"]
    for path in segment_paths:
        cmd.extend([*MEDIA_INPUT, "-i", path])

    filters: list[str] = []
    labels: list[str] = []
    for index, (start, duration) in enumerate(
        zip(start_seconds, duration_seconds, strict=True)
    ):
        delay_ms = max(round(start * 1000), 0)
        clip_duration = max(duration, 0.001)
        label = f"a{index}"
        filters.append(
            f"[{index}:a]atrim=0:{clip_duration:.3f},"
            f"asetpts=PTS-STARTPTS,adelay={delay_ms}|{delay_ms}[{label}]"
        )
        labels.append(f"[{label}]")
    filters.append(
        "".join(labels)
        + f"amix=inputs={len(labels)}:normalize=0:duration=longest,apad[aout]"
    )

    total_duration = max(
        start + duration
        for start, duration in zip(start_seconds, duration_seconds, strict=True)
    )
    cmd.extend(
        [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[aout]",
            "-t",
            f"{total_duration:.3f}",
            "-c:a",
            "aac",
            output_path,
        ]
    )

    try:
        subprocess.run(cmd, capture_output=True, timeout=600, check=True)
        return True
    except subprocess.CalledProcessError as exc:
        logger.error("FFmpeg audio segment compose failed: %s", exc.stderr)
        return False
    except subprocess.TimeoutExpired as exc:
        logger.error("FFmpeg audio segment compose timed out: %s", exc)
        return False


def burn_subtitles_ffmpeg(
    video_path: str,
    subtitle_path: str,
    output_path: str,
) -> bool:
    """Burn SRT subtitles into a video file."""
    style = (
        "FontName=Noto Sans CJK SC,"
        "FontSize=24,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "BorderStyle=1,"
        "Outline=2,"
        "Shadow=0,"
        "Alignment=2,"
        "MarginV=70"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        video_path,
        "-vf",
        f"subtitles={_escape_subtitle_filter_path(subtitle_path)}:force_style='{style}'",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-c:a",
        "copy",
        output_path,
    ]

    try:
        subprocess.run(cmd, capture_output=True, timeout=600, check=True)
        return True
    except subprocess.CalledProcessError as exc:
        logger.error("FFmpeg subtitle burn failed: %s", exc.stderr)
        return False


def _escape_subtitle_filter_path(path: str) -> str:
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
