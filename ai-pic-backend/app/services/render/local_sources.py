"""Resolve only registered, owned inputs for one timeline render."""

from __future__ import annotations

import subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.repositories.timeline_repository import MediaAssetRepository
from app.services.mv_assets import PREFIX, private_file, private_root

LOCAL_PREFIXES = (PREFIX, "/uploads/")
# Scope path capabilities to this async job, never the global download helpers.
_authorized: ContextVar[dict[str, Path] | None] = ContextVar(
    "render_files", default=None
)


def local_input(url: str) -> Path | None:
    files = _authorized.get()
    if files is not None:
        if url not in files:
            raise ValueError("Unregistered input in a local render")
        return files[url]
    if url.startswith(LOCAL_PREFIXES):
        raise ValueError("Local input requires a timeline render")
    return None


def _uploaded_file(url: str) -> Path:
    name = url.removeprefix("/uploads/")
    if not name or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError
    root = Path(settings.UPLOAD_DIR).resolve()
    path = root / name
    if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
        raise ValueError
    return path


def _owned_input(repo, timeline, owner, url, kind, label):
    asset = repo.find_by_location(asset_type=kind, file_url=url)
    if not asset or asset.created_by != owner:
        raise ValueError(f"Missing or unauthorized {kind} for {label}")
    private = url.startswith(PREFIX)
    scope = (asset.extra_metadata or {}).get("timeline_id")
    # Timeline edits can synthesize a MediaAsset from untrusted asset_ref data.
    # Only the ingest/render workflows record a timeline_id or an upload origin.
    if not scope and asset.origin not in {"upload", "generated", "provider_rework"}:
        raise ValueError(f"Unregistered {kind} for {label}")
    if (private or scope is not None) and scope != timeline.id:
        raise ValueError(f"Wrong timeline for {label}")
    try:
        return private_file(url) if private else _uploaded_file(url)
    except (ValueError, RuntimeError, OSError):
        raise ValueError(f"Missing or unsafe {kind} for {label}") from None


def _sources(clips, audio):
    yield from ((clip.url, "video", clip.clip_id) for clip in clips)
    if audio and audio.url:
        yield audio.url, "audio", "episode_audio"
    if audio:
        yield from ((s.url, "audio", s.clip_id) for s in audio.segments)


def _contains_private_asset(value):
    if isinstance(value, dict):
        return any(_contains_private_asset(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_private_asset(item) for item in value)
    return isinstance(value, str) and value.strip().startswith(PREFIX)


@contextmanager
def local_render_inputs(db, timeline, job, user_id, clips, audio):
    """Reject mixed network/local inputs before any network or FFmpeg activity."""
    sources = list(_sources(clips, audio))
    original = (timeline.spec or {}).get("source") or {}
    local = any(url.startswith(LOCAL_PREFIXES) for url, _, _ in sources)
    imported = isinstance(original, dict) and original.get("kind") == "mv_import"
    if not local and not imported and not _contains_private_asset(timeline.spec):
        yield False
        return
    if not all(url.startswith(LOCAL_PREFIXES) for url, _, _ in sources):
        raise ValueError("Local timelines cannot mix local and remote media")
    owner = user_id or job.created_by
    if not owner or owner != job.created_by or owner != timeline.created_by:
        raise ValueError("Unauthorized local timeline render")
    if timeline.episode.story.user_id != owner:
        raise ValueError("Unauthorized local project")
    repo = MediaAssetRepository(db)
    files = {}
    for url, kind, label in sources:
        files[url] = _owned_input(repo, timeline, owner, url, kind, label)
    token = _authorized.set(files)
    try:
        yield True
    except (OSError, subprocess.SubprocessError):
        # Keep process commands and local filenames out of render job responses.
        raise ValueError("Unable to read or process local media") from None
    finally:
        _authorized.reset(token)


def store_private_render(data: bytes) -> str:
    try:
        return _write_render(data)
    except OSError:
        raise ValueError("Unable to store private output") from None


def _write_render(data: bytes) -> str:
    root = private_root()
    directory = root / "renders"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or directory.resolve().parent != root:
        raise ValueError("Invalid private render directory")
    name = f"{uuid4().hex}.mp4"
    target = directory / name
    with target.open("xb") as output:
        try:
            target.chmod(0o600)
            output.write(data)
            output.flush()
        except OSError:
            target.unlink(missing_ok=True)
            raise
    return f"{PREFIX}renders/{name}"
