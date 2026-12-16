"""Generate a small, local JPEG only after the original passed ownership checks."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from threading import Lock

from fastapi import HTTPException

# Bound concurrent decoders per worker and coalesce duplicate requests.
_LOCKS = tuple(Lock() for _ in range(4))


# Restrict decoding to one local MOV-family file. Never resolve external
# references or accept user-provided command arguments.
_INPUT = (
    "ffmpeg",
    "-nostdin",
    "-v",
    "error",
    "-filter_threads",
    "1",
    "-protocol_whitelist",
    "file",
    "-f",
    "mov",
    "-enable_drefs",
    "0",
    "-threads",
    "1",
    "-max_pixels",
    "67108864",
)


def _frame(path: Path, offset: float) -> bytes:
    command = [
        *_INPUT,
        "-ss",
        f"{offset:.3f}",
        "-i",
        str(path),
        "-map",
        "0:V:0",
        "-an",
        "-sn",
        "-dn",
        "-frames:v",
        "1",
        "-vf",
        "scale=640:min(4096\\,max(2\\,2*round(320/dar))):flags=bilinear,setsar=1",
        "-map_metadata",
        "-1",
        "-threads",
        "1",
        "-c:v",
        "mjpeg",
        "-q:v",
        "4",
        "-f",
        "image2pipe",
        "pipe:1",
    ]
    try:
        return subprocess.check_output(
            command, timeout=10, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    except FileNotFoundError:
        raise HTTPException(503, "FFmpeg is required for previews") from None
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Video preview timed out") from None
    except subprocess.SubprocessError:
        raise HTTPException(422, "Could not decode video preview") from None


def private_poster(video: Path, duration_ms: int | None) -> Path:
    # Upload UUIDs never change content. Keep posters inside the same private
    # directory and outside the URL whitelist, even when they are cached.
    target = video.with_suffix(".poster.jpg")
    with _LOCKS[hash(video) % len(_LOCKS)]:
        if target.is_symlink():
            raise HTTPException(404, "Media not found")
        if target.is_file():
            return target
        offset = min(0.4, (duration_ms or 0) / 2000)
        frame = _frame(video, offset)
        if not frame and offset:
            frame = _frame(video, 0)
        if not frame.startswith(b"\xff\xd8") or not frame.endswith(b"\xff\xd9"):
            raise HTTPException(422, "No video preview available")
        temp = tempfile.NamedTemporaryFile(dir=video.parent, delete=False)
        staging = Path(temp.name)
        try:
            with temp:
                temp.write(frame)
            staging.replace(target)
        finally:
            staging.unlink(missing_ok=True)
    return target
