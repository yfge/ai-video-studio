"""Exercise the private generation path without any external providers."""

import hashlib
import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest
from app.core.config import settings
from app.core.middleware import get_current_active_user
from app.models.task import Task, TaskType
from app.models.timeline import (
    MediaAsset,
    RenderJob,
    Timeline,
    TimelineClipAsset,
    TimelineRevision,
)
from app.services.mv_assets import PREFIX, private_file, private_root
from app.services.mv_generated_assets import create_cut, save_generated
from app.services.render.timeline_render_service import TimelineRenderService
from fastapi import HTTPException
from sqlalchemy import select
from tests.test_timeline_api import _bootstrap_episode


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("Requires ffmpeg and ffprobe")
    folder = tmp_path_factory.mktemp("sources")
    result = {}
    for kind, name, source, options in [
        ("image", "still.png", "color=c=red:s=128x96", ["-frames:v", "1"]),
        ("audio", "song.mp3", "sine=frequency=440:d=1.5", ["-c:a", "libmp3lame"]),
        ("video", "clip.mp4", "testsrc2=s=128x96:r=24:d=1", ["-c:v", "libx264"]),
    ]:
        path = folder / name
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                source,
                *options,
                str(path),
            ],
            check=True,
            timeout=20,
        )
        result[kind] = path.read_bytes()
    return result


@pytest.fixture
def context(tmp_path, monkeypatch, client, db_session):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    episode, script = _bootstrap_episode(db_session)
    params = dict(kind="mv_production", episode_id=episode.id, script_id=script.id)
    task = Task(
        title="Test",
        user_id=episode.story.user_id,
        task_type=TaskType.TIMELINE_PIPELINE,
        parameters=json.dumps(params),
        target_business_id=script.business_id,
    )
    db_session.add(task)
    db_session.commit()
    return dict(task_id=task.id, user_id=task.user_id)


@pytest.fixture
def cut(db_session, context, samples):
    def store(kind):
        return save_generated(db_session, **context, kind=kind, data=samples[kind])

    params = json.loads(db_session.get(Task, context["task_id"]).parameters)
    image, audio, a, b = (store(kind) for kind in ("image", "audio", "video", "video"))
    return dict(
        **context,
        title="MV",
        episode_id=params["episode_id"],
        script_id=params["script_id"],
        reference_id=image.id,
        audio_id=audio.id,
        shots=[
            dict(asset_id=a.id, name="First", duration_ms=750),
            dict(asset_id=b.id, name="Last", duration_ms=audio.duration_ms - 750),
        ],
    )


def test_private_media(db_session, client, cut, samples):
    assets = list(db_session.scalars(select(MediaAsset)))
    assert len({private_file(a.file_url).parent for a in assets}) == 4
    for asset in assets:
        path = private_file(asset.file_url)
        assert path.stat().st_mode & 0o777 == 0o600
        assert path.parent.stat().st_mode & 0o777 == 0o700
        assert asset.created_by == cut["user_id"] and asset.origin == "generated"
        assert asset.hash == hashlib.sha256(samples[asset.asset_type]).hexdigest()
        assert asset.extra_metadata["mv_task_id"] == cut["task_id"]
        assert (
            asset.extra_metadata["provider"]
            == {"audio": "minimax", "image": "codex", "video": "h3"}[asset.asset_type]
        )
    image = db_session.get(MediaAsset, cut["reference_id"])
    video = db_session.get(MediaAsset, cut["shots"][0]["asset_id"])
    response = client.get(image.file_url)
    assert response.headers["content-type"] == "image/png"
    assert response.content == samples["image"]
    assert client.get(image.file_url + "?poster=1").status_code == 404
    assert client.get(video.file_url + "?poster=1").content.startswith(b"\xff\xd8")
    overrides = client.app.dependency_overrides
    overrides[get_current_active_user] = lambda: SimpleNamespace(id=cut["user_id"] + 1)
    assert client.get(image.file_url).status_code == 404
    assert client.get(video.file_url + "?poster=1").status_code == 404
    # Timeline edits may synthesize a new row pointing at a deleted original.
    for asset in (image, video):
        asset.is_deleted = True
        db_session.add(
            MediaAsset(
                asset_type=asset.asset_type,
                origin="timeline_spec",
                file_url=asset.file_url,
                created_by=cut["user_id"] + 1,
            )
        )
        db_session.flush()
        assert client.get(asset.file_url).status_code == 404
    del overrides[get_current_active_user]
    assert client.get(image.file_url).status_code in (401, 403)


def _create_and_check(db_session, cut):
    def enrich(timeline):
        db_session.flush()
        timeline.spec["source"]["style"] = "test"

    timeline = create_cut(db_session, **cut, enrich=enrich)
    db_session.refresh(timeline)
    spec = timeline.spec
    audio = db_session.get(MediaAsset, cut["audio_id"])
    assert spec["source"]["kind"] == "mv_import"
    assert spec["source"]["mv_task_id"] == cut["task_id"]
    assert spec["source"]["reference_image"]["media_asset_id"] == cut["reference_id"]
    assert spec["source"]["episode_audio"]["url"] == audio.file_url
    assert spec["source"]["style"] == "test"
    assert spec["fps"] == 24 and spec["resolution"] == "1280x720"
    assert spec["duration_ms"] == audio.duration_ms
    videos, bgm = spec["tracks"]
    assert videos["clips"][1]["text"] == "Last"
    assert (
        videos["clips"][1]["end_ms"] == bgm["clips"][0]["end_ms"] == audio.duration_ms
    )
    assert db_session.scalars(select(TimelineRevision)).one().spec == spec
    assert len(db_session.scalars(select(MediaAsset)).all()) == 4
    ids = {cut["audio_id"], *(s["asset_id"] for s in cut["shots"])}
    assert set(db_session.scalars(select(TimelineClipAsset.media_asset_id))) == ids
    for asset_id in ids:
        asset = db_session.get(MediaAsset, asset_id)
        assert asset.extra_metadata["timeline_id"] == timeline.id
    return timeline, audio


@pytest.mark.asyncio
async def test_cut_renders(db_session, cut, monkeypatch, client):
    def block(*args, **kwargs):
        pytest.fail("Expected a private render without network access")

    monkeypatch.setattr("aiohttp.ClientSession.get", block)
    monkeypatch.setattr(
        "app.services.render.timeline_render_output.upload_bytes", block
    )
    timeline, audio = _create_and_check(db_session, cut)
    job = RenderJob(
        timeline=timeline,
        timeline_version=1,
        created_by=cut["user_id"],
        render_type="final",
        preset_hash="generated",
        preset={"audio_mode": "required"},
    )
    db_session.add(job)
    db_session.commit()
    result = await TimelineRenderService(db_session).process_render_job(
        job.id, cut["user_id"]
    )
    assert result.status == "succeeded", result.log
    assert result.log["output_url"].startswith(PREFIX + "renders/")
    assert client.get(result.log["output_url"]).status_code == 200
    assert client.get(result.log["output_url"] + "?poster=1").status_code == 404
    probe = result.log["render_probe"]
    assert (probe["width"], probe["height"], probe["fps"]) == (1280, 720, 24)
    assert probe["frame_count"] == round(audio.duration_ms * 24 / 1000)
    assert probe["audio_duration_seconds"] == pytest.approx(
        audio.duration_ms / 1000, abs=1 / 24
    )


def test_rollback_cleans_files_and_draft(db_session, cut):
    create_cut(db_session, **cut)
    db_session.rollback()
    assert not list(private_root().iterdir())
    assert db_session.scalar(select(Timeline)) is None
    assert db_session.scalar(select(MediaAsset)) is None


@pytest.mark.parametrize("kind", ["unknown", "image", "audio", "video"])
def test_invalid_generated_media(db_session, context, kind):
    with pytest.raises(HTTPException):
        save_generated(db_session, **context, kind=kind, data=b"invalid")
    assert not list(private_root().iterdir())


@pytest.mark.parametrize(
    "failure",
    ["user", "episode", "task", "owner", "type", "scope", "total", "duration"],
)
def test_invalid_cut(db_session, cut, failure):
    audio = db_session.get(MediaAsset, cut["audio_id"])
    if failure == "user":
        cut["user_id"] += 1
    elif failure == "episode":
        cut["episode_id"] += 1
    elif failure == "task":
        db_session.get(Task, cut["task_id"]).target_business_id = "wrong"
    elif failure == "owner":
        audio.created_by += 1
    elif failure == "type":
        cut["reference_id"] = cut["audio_id"]
    elif failure == "scope":
        audio.extra_metadata = {"mv_task_id": cut["task_id"] + 1}
    elif failure == "total":
        cut["shots"][0]["duration_ms"] += 1
    elif failure == "duration":
        cut["shots"][0]["duration_ms"] = 1001
        cut["shots"][1]["duration_ms"] = audio.duration_ms - 1001
    db_session.flush()
    with pytest.raises(HTTPException):
        create_cut(db_session, **cut)
    assert db_session.scalar(select(Timeline)) is None
