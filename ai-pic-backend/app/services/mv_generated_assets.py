"""Private generated MV originals and editable cuts within a worker transaction."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from app.models.task import TaskType
from app.models.timeline import MediaAsset, Timeline
from app.repositories.task_repository import TaskRepository
from app.repositories.timeline_repository import MediaAssetRepository
from app.services.mv_assets import PREFIX, media_properties, private_file, private_root
from app.services.mv_import import Manifest, Shot, finish_cut, new_draft, owned_script
from fastapi import HTTPException
from PIL import Image
from pydantic import Field, ValidationError
from sqlalchemy import event
from sqlalchemy.orm import Session

_FORMATS = {
    "image": (".png", "codex"),
    "audio": (".mp3", "minimax"),
    "video": (".mp4", "h3"),
}


class GeneratedShot(Shot):
    asset_id: int = Field(gt=0)
    duration_ms: int = Field(ge=1, le=86_400_000)


def _task_context(db, task_id, user_id):
    task = TaskRepository(db).get_user_task(task_id=task_id, user_id=user_id)
    if not task or task.task_type != TaskType.TIMELINE_PIPELINE:
        raise HTTPException(404, "MV task not found")
    try:
        params = json.loads(task.parameters or "{}")
    except ValueError:
        params = {}
    if not isinstance(params, dict) or params.get("kind") != "mv_production":
        raise HTTPException(404, "MV task not found")
    return task.target_business_id, params


def _track_folder(db: Session, folder: Path) -> None:
    # Flush makes rows visible to this worker only. Delete uncommitted files on
    # rollback/close, including a released savepoint if the outer transaction fails.
    if "mv_folders" not in db.info:
        db.info["mv_folders"] = {}
        event.listen(db, "after_commit", _keep_folders)
        event.listen(db, "after_transaction_end", _remove_folders)
    tx = db.get_nested_transaction() or db.get_transaction()
    db.info["mv_folders"].setdefault(tx, []).append(folder)


def _keep_folders(db):
    tx = db.get_nested_transaction() or db.get_transaction()
    folders = db.info["mv_folders"].pop(tx, [])
    if tx.parent is not None:
        db.info["mv_folders"].setdefault(tx.parent, []).extend(folders)


def _remove_folders(db, tx):
    for folder in db.info["mv_folders"].pop(tx, []):
        shutil.rmtree(folder, ignore_errors=True)


def _verify_png(path: Path) -> None:
    try:
        with Image.open(path, formats=["PNG"]) as image:
            image.verify()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Invalid reference PNG") from None


def save_generated(
    db: Session, *, task_id: int, user_id: int, kind: str, data: bytes
) -> MediaAsset:
    _task_context(db, task_id, user_id)
    if kind not in _FORMATS or not data:
        raise HTTPException(422, "Invalid generated media")
    if len(data) > 512 * 1024 * 1024:
        raise HTTPException(413, "Media file too large")
    suffix, provider = _FORMATS[kind]
    folder = private_root() / uuid4().hex
    folder.mkdir(mode=0o700)
    path = folder / (uuid4().hex + suffix)
    try:
        with path.open("xb") as dest:
            path.chmod(0o600)
            dest.write(data)
        if kind == "image":
            _verify_png(path)
        mime, duration = media_properties(path)
        asset = MediaAssetRepository(db).create(
            asset_type=kind,
            origin="generated",
            file_url=f"{PREFIX}{folder.name}/{path.name}",
            mime_type=mime,
            hash=hashlib.sha256(data).hexdigest(),
            duration_ms=duration,
            extra_metadata={"mv_task_id": task_id, "provider": provider},
            created_by=user_id,
        )
        db.flush()
        _track_folder(db, folder)
        return asset
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def _asset(db, asset_id, kind, task_id, user_id) -> MediaAsset:
    asset = MediaAssetRepository(db).get_by(
        id=asset_id,
        created_by=user_id,
        origin="generated",
        asset_type=kind,
        is_deleted=False,
    )
    meta = (asset.extra_metadata or {}) if asset else {}
    if not asset or meta.get("mv_task_id") != task_id:
        raise HTTPException(404, "Generated MV asset not found")
    if meta.get("timeline_id") is not None:
        raise HTTPException(409, "Asset already belongs to a cut")
    try:
        path = private_file(asset.file_url or "")
    except (ValueError, RuntimeError, OSError):
        raise HTTPException(404, "Generated MV file not found") from None
    if path.suffix != _FORMATS[kind][0] or path.parent.name == "renders":
        raise HTTPException(422, "Invalid generated MV file")
    if kind != "image" and not asset.duration_ms:
        raise HTTPException(422, "Missing generated MV asset duration")
    return asset


def _plan(title: str, shots: list[dict]) -> list[GeneratedShot]:
    if not 1 <= len(title.strip()) <= 255 or not 1 <= len(shots) <= 500:
        raise HTTPException(422, "Expected a title and 1 to 500 shots")
    try:
        return [GeneratedShot.model_validate(shot) for shot in shots]
    except ValidationError:
        raise HTTPException(422, "Invalid generated shot") from None


def create_cut(
    db: Session,
    *,
    task_id: int,
    user_id: int,
    episode_id: int,
    script_id: int,
    title: str,
    audio_id: int,
    reference_id: int,
    shots: list[dict],
    enrich: Callable[[Timeline], None] | None = None,
) -> Timeline:
    target, params = _task_context(db, task_id, user_id)
    script = owned_script(db, episode_id, script_id, user_id)
    if (
        target != script.business_id
        or params.get("episode_id") != episode_id
        or params.get("script_id") != script_id
    ):
        raise HTTPException(404, "MV task script not found")
    plan = _plan(title, shots)
    audio = _asset(db, audio_id, "audio", task_id, user_id)
    reference = _asset(db, reference_id, "image", task_id, user_id)
    videos = [_asset(db, s.asset_id, "video", task_id, user_id) for s in plan]
    if sum(s.duration_ms for s in plan) != audio.duration_ms:
        raise HTTPException(422, "Shot durations must match the music")
    if any(s.duration_ms > v.duration_ms for s, v in zip(plan, videos)):
        raise HTTPException(422, "Shot exceeds source video duration")
    config = Manifest(fps=24, resolution="1280x720", shots=plan)
    timeline = new_draft(db, script, title.strip(), user_id)
    for asset in [audio, *videos]:
        asset.extra_metadata = {**asset.extra_metadata, "timeline_id": timeline.id}
    return finish_cut(
        db,
        timeline,
        config,
        videos,
        audio,
        task_id=task_id,
        reference=reference,
        enrich=enrich,
    )
