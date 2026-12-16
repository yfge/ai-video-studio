"""Import an ordered local cut as a new, editable Timeline Spec v1."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from app.models.timeline import MediaAsset, Timeline
from app.repositories.script_repository import ScriptRepository
from app.repositories.timeline_repository import TimelineRepository
from app.schemas.timeline import TimelineResponse
from app.services.mv_assets import private_file, private_root, store_upload
from app.services.timeline_clip_asset_lineage import TimelineClipAssetLineageService
from app.services.timeline_responses import timeline_response
from app.services.timeline_revision_service import TimelineRevisionService
from app.services.timeline_spec_api_guard import validate_persisted_timeline_spec_or_400
from fastapi import HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified


class Shot(BaseModel, extra="forbid", strict=True):
    name: str | None = Field(None, max_length=240)
    duration_ms: int | None = Field(None, ge=1, le=86_400_000)


class Manifest(BaseModel, extra="forbid", strict=True):
    fps: int = Field(24, ge=1, le=60)
    resolution: str = Field("1920x1080", pattern=r"^[0-9]{2,4}x[0-9]{2,4}$")
    shots: list[Shot] | None = Field(None, min_length=1, max_length=500)


def _parse_manifest(raw: str, count: int) -> Manifest:
    try:
        manifest = Manifest.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(422, "Invalid MV manifest") from None
    if manifest.shots is not None and len(manifest.shots) != count:
        raise HTTPException(422, "Expected one manifest shot per video")
    if any(
        n % 2 or not 64 <= n <= 4096 for n in map(int, manifest.resolution.split("x"))
    ):
        raise HTTPException(422, "Expected even frame dimensions in 64..4096")
    return manifest


def _ref(asset: MediaAsset) -> dict:
    return {
        "media_asset_id": asset.id,
        "url": asset.file_url,
        "mime_type": asset.mime_type,
        "duration_ms": asset.duration_ms,
    }


def _clip(track: str, index: int, start: int, end: int, **extra) -> dict:
    key = f"mv_{index:03d}" if track == "video" else f"mv_{track}_{index:03d}"
    return {
        "clip_id": key,
        "track_type": track,
        "scene_id": "mv",
        "scene_number": 1,
        "beat_id": key,
        "ordinal": index,
        "start_ms": start,
        "end_ms": end,
        "duration_ms": end - start,
        "source": {"kind": "manual"},
        **extra,
    }


def _time(value: str) -> int:
    match = re.fullmatch(r"(\d{1,2}):([0-5]\d):([0-5]\d)[,.](\d{3})", value)
    if not match:
        raise HTTPException(422, "Invalid subtitle timestamp")
    h, m, s, ms = map(int, match.groups())
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def _subtitles(path: Path, duration: int) -> list[dict]:
    try:
        data = path.read_text(encoding="utf-8-sig").strip()
    except UnicodeError:
        raise HTTPException(422, "SRT must be UTF-8") from None
    clips = []
    previous = 0
    for i, block in enumerate(re.split(r"\n[ \t]*\n+", data), 1):
        lines = block.splitlines()
        if (
            len(lines) < 3
            or not lines[0].strip().isdigit()
            or lines[1].count("-->") != 1
        ):
            raise HTTPException(422, "Invalid SRT block")
        start, end = (_time(t.strip()) for t in lines[1].split("-->"))
        text = "\n".join(lines[2:]).strip()
        if not text or not previous <= start < end <= duration or i > 5000:
            raise HTTPException(422, "Invalid or overlapping SRT cue")
        clips.append(_clip("subtitle", i, start, end, text=text, speaker_name="歌词"))
        previous = end
    return clips


def _spec(timeline: Timeline, manifest: Manifest, videos, audio, subtitles) -> dict:
    clips = []
    start = 0
    for i, video in enumerate(videos, 1):
        shot = manifest.shots[i - 1] if manifest.shots else Shot()
        length = shot.duration_ms or video.duration_ms
        end = start + length
        if length > video.duration_ms or end > 86_400_000:
            raise HTTPException(422, f"Shot {i} exceeds available duration")
        if round(end * manifest.fps / 1000) <= round(start * manifest.fps / 1000):
            raise HTTPException(422, f"Shot {i} is shorter than one frame")
        name = (shot.name or "").strip() or f"镜头 {i:02d}"
        clips.append(_clip("video", i, start, end, text=name, asset_ref=_ref(video)))
        start = end
    source = {"kind": "mv_import"}
    tracks = [{"track_type": "video", "clips": clips}]
    if audio:
        ref = {"kind": "episode_audio", **_ref(audio)}
        source["episode_audio"] = ref
        bgm = _clip("bgm", 1, 0, min(start, audio.duration_ms), asset_ref=ref)
        tracks.append({"track_type": "bgm", "clips": [bgm]})
    if subtitles:
        source["captions"] = _ref(subtitles)
        cues = _subtitles(private_file(subtitles.file_url), start)
        tracks.append({"track_type": "subtitle", "clips": cues})
    return {
        "spec_version": "timeline.v1",
        "version": timeline.version,
        "timeline_id": timeline.id,
        "episode_id": timeline.episode_id,
        "script_id": timeline.script_id,
        "source_audio_timeline_version": 1,
        "fps": manifest.fps,
        "resolution": manifest.resolution,
        "duration_ms": start,
        "source": source,
        "tracks": tracks,
    }


def owned_script(db: Session, episode_id: int, script_id: int, user_id: int):
    script = ScriptRepository(db).get_with_relations(
        script_id=script_id, user_id=user_id
    )
    if script is None or script.episode_id != episode_id:
        raise HTTPException(404, "Episode script not found")
    return script


def new_draft(db: Session, script, title: str, user_id: int) -> Timeline:
    timeline = TimelineRepository(db).create(
        episode_id=script.episode_id,
        episode_business_id=script.episode.business_id,
        script_id=script.id,
        script_business_id=script.business_id,
        title=title,
        status="draft",
        spec={},
        version=1,
        source_audio_timeline_version=1,
        created_by=user_id,
        updated_by=user_id,
    )
    db.flush()
    return timeline


def finish_cut(
    db: Session,
    timeline: Timeline,
    config: Manifest,
    videos: list[MediaAsset],
    audio: MediaAsset | None,
    srt: MediaAsset | None = None,
    *,
    task_id: int | None = None,
    reference: MediaAsset | None = None,
    enrich: Callable[[Timeline], None] | None = None,
) -> Timeline:
    user_id = timeline.created_by
    spec = _spec(timeline, config, videos, audio, srt)
    if reference is not None:
        spec["source"].update(mv_task_id=task_id, reference_image=_ref(reference))
    timeline.spec = spec
    if enrich is not None:
        enrich(timeline)
        flag_modified(timeline, "spec")
    validate_persisted_timeline_spec_or_400(timeline)
    TimelineClipAssetLineageService(db).sync_timeline_assets(timeline, user_id=user_id)
    TimelineRevisionService(db).ensure_revision(
        timeline, reason="mv_import", user_id=user_id
    )
    db.flush()
    return timeline


def _persist(db, script, title, user_id, folder, config, clips, music, captions):
    timeline = new_draft(db, script, title, user_id)
    videos = [
        store_upload(db, folder, file, "video", timeline.id, user_id) for file in clips
    ]
    audio = music and store_upload(db, folder, music, "audio", timeline.id, user_id)
    srt = captions and store_upload(
        db, folder, captions, "subtitle", timeline.id, user_id
    )
    finish_cut(db, timeline, config, videos, audio, srt)
    return timeline_response(timeline)


def import_mv(
    db: Session,
    *,
    episode_id: int,
    script_id: int,
    user_id: int,
    title: str,
    clips: list[UploadFile],
    music: UploadFile | None,
    captions: UploadFile | None,
    manifest: str,
) -> TimelineResponse:
    script = owned_script(db, episode_id, script_id, user_id)
    if not title.strip() or not 1 <= len(clips) <= 500:
        raise HTTPException(422, "Expected a title and 1 to 500 clips")
    files = [*clips, music, captions]
    if sum(f.size or 0 for f in files if f) > 4 * 1024**3:
        raise HTTPException(413, "MV import exceeds 4 GiB")
    config = _parse_manifest(manifest, len(clips))
    folder = private_root() / uuid4().hex
    folder.mkdir(mode=0o700)
    try:
        result = _persist(
            db, script, title.strip(), user_id, folder, config, clips, music, captions
        )
        db.commit()
        return result
    except Exception:
        db.rollback()
        shutil.rmtree(folder, ignore_errors=True)
        raise
