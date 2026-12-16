"""Private, local-only media for imported timeline cuts and their renders."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.models.timeline import MediaAsset
from app.repositories.timeline_repository import MediaAssetRepository
from app.services.mv_poster import private_poster
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

PREFIX = "/api/v1/mv-assets/"
_TYPES = {
    ".mp4": ("video", "video/mp4", "mov"),
    ".mov": ("video", "video/quicktime", "mov"),
    ".m4v": ("video", "video/mp4", "mov"),
    ".mp3": ("audio", "audio/mpeg", "mp3"),
    ".wav": ("audio", "audio/wav", "wav"),
    ".m4a": ("audio", "audio/mp4", "mov"),
    ".flac": ("audio", "audio/flac", "flac"),
    ".aac": ("audio", "audio/aac", "aac"),
    ".ogg": ("audio", "audio/ogg", "ogg"),
    ".srt": ("subtitle", "application/x-subrip", "srt"),
}


def private_root() -> Path:
    """Keep private originals outside the server's public StaticFiles mount."""
    uploads = Path(settings.UPLOAD_DIR).resolve()
    root = uploads.parent / "mv-assets"
    if root.is_symlink() or root.is_relative_to(uploads):
        raise ValueError("Invalid private media directory")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root


def private_file(url: str) -> Path:
    relative = url.removeprefix(PREFIX)
    if not url.startswith(PREFIX) or not re.fullmatch(
        r"(?:[0-9a-f]{32}|renders)/[0-9a-f]{32}\.[a-z0-9]+", relative
    ):
        raise ValueError("Invalid private media URL")
    path = private_root() / relative
    if path.suffix not in _TYPES or path.resolve() != path:
        raise ValueError("Invalid private media path")
    if not path.is_file():
        raise FileNotFoundError
    return path


def owned_file(
    db: Session, url: str, user_id: int, *, poster: bool = False
) -> tuple[Path, str]:
    try:
        path = private_file(url)
    except (OSError, RuntimeError, ValueError):
        raise HTTPException(404, "Media not found") from None
    kind, mime, _ = _TYPES[path.suffix]
    asset = MediaAssetRepository(db).find_by_location(asset_type=kind, file_url=url)
    if asset is None or asset.created_by != user_id:
        raise HTTPException(404, "Media not found")
    if poster:
        if kind != "video" or asset.origin != "upload" or path.parent.name == "renders":
            raise HTTPException(404, "Media not found")
        return private_poster(path, asset.duration_ms), "image/jpeg"
    return path, mime


def _duration_ms(path: Path, kind: str, demuxer: str) -> int:
    # Pin both container and protocol. Uploaded playlists must not fetch resources.
    command = [
        "ffprobe",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-f",
        demuxer,
        "-select_streams",
        "v:0" if kind == "video" else "a:0",
        "-show_entries",
        "stream=duration:format=duration",
        "-of",
        "json",
        str(path),
    ]
    try:
        raw = subprocess.check_output(
            command, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20
        )
        info = json.loads(raw)
        stream = info["streams"][0]
        seconds = stream.get("duration") or info["format"]["duration"]
        duration = round(float(seconds) * 1000)
        if not 0 < duration <= 86_400_000:
            raise ValueError
        return duration
    except FileNotFoundError:
        raise HTTPException(503, "FFprobe is required to import media") from None
    except (
        subprocess.SubprocessError,
        ValueError,
        OverflowError,
        KeyError,
        IndexError,
    ):
        raise HTTPException(422, f"Invalid {kind} or unknown duration") from None


def store_upload(
    db: Session,
    directory: Path,
    upload: UploadFile,
    kind: str,
    timeline_id: int,
    user_id: int,
) -> MediaAsset:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in _TYPES or _TYPES[suffix][0] != kind:
        raise HTTPException(422, f"Unsupported {kind} file")
    _, mime, demuxer = _TYPES[suffix]
    path = directory / (uuid4().hex + suffix)
    remaining = (2 if kind == "subtitle" else 512) * 1024 * 1024
    with path.open("xb") as dest:
        while data := upload.file.read(1024 * 1024):
            remaining -= len(data)
            if remaining < 0:
                raise HTTPException(413, "Media file too large")
            dest.write(data)
    duration = None if kind == "subtitle" else _duration_ms(path, kind, demuxer)
    asset = MediaAssetRepository(db).create(
        asset_type=kind,
        origin="upload",
        file_url=f"{PREFIX}{directory.name}/{path.name}",
        mime_type=mime,
        duration_ms=duration,
        extra_metadata={"timeline_id": timeline_id},
        created_by=user_id,
    )
    db.flush()
    return asset
