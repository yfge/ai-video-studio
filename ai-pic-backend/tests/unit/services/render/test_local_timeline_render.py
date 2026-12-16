"""Synthetic end-to-end tests of native, private timeline rendering."""

import shutil
import subprocess
from array import array
from uuid import uuid4

import pytest
from app.core.config import settings
from app.models.timeline import MediaAsset
from app.services.mv_assets import PREFIX, private_file, private_root
from app.services.render.local_sources import local_input
from app.services.render.timeline_render_service import TimelineRenderService
from tests.unit.services.render.test_timeline_render_service import _bootstrap_timeline


@pytest.fixture()
def local_job(db_session, monkeypatch, tmp_path):
    def block_network(*args, **kwargs):
        pytest.fail("Local renders must never contact a remote service")

    monkeypatch.setattr("aiohttp.ClientSession.get", block_network)
    monkeypatch.setattr(
        "app.services.render.timeline_render_output.upload_bytes", block_network
    )
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    directory = private_root() / uuid4().hex
    directory.mkdir()
    video = directory / f"{uuid4().hex}.mp4"
    master = directory / f"{uuid4().hex}.wav"
    video_url = f"{PREFIX}{directory.name}/{video.name}"
    audio_url = f"{PREFIX}{directory.name}/{master.name}"
    clips = [
        {"clip_id": "a", "start_ms": 0, "end_ms": 700, "video_url": video_url},
        {"clip_id": "b", "start_ms": 700, "end_ms": 2000, "video_url": video_url},
    ]
    spec = {
        "spec_version": "timeline.v1",
        "source": {"kind": "mv_import", "episode_audio": {"url": audio_url}},
        "duration_ms": 2000,
        "tracks": [{"track_type": "video", "clips": clips}],
    }
    user, timeline, job = _bootstrap_timeline(db_session, spec=spec)
    job.created_by = timeline.created_by = timeline.episode.story.user_id = user.id
    job.preset = {"resolution": "128x96", "fps": 24}
    for kind, url in (("audio", audio_url), ("video", video_url)):
        db_session.add(
            MediaAsset(
                asset_type=kind,
                origin="upload",
                file_url=url,
                created_by=user.id,
                extra_metadata={"timeline_id": timeline.id},
            )
        )
    db_session.commit()
    return user, timeline, job, video, master


def _ffmpeg(*args):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", *args])


@pytest.mark.asyncio
@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg required"
)
@pytest.mark.parametrize(
    ("mode", "frequency"),
    [("required", 440), ("original", 330), ("mute", None), ("auto", -1)],
)
async def test_private_render_audio_and_duration(
    db_session, local_job, mode, frequency
):
    user, timeline, job, video, master = local_job
    job.preset = {**job.preset, "audio_mode": mode}
    db_session.commit()
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=128x96:r=24:d=1.5",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=330:d=1.5",
        "-c:v",
        "libx264",
        str(video),
    )
    seconds = 1 if frequency == -1 else 2
    _ffmpeg("-f", "lavfi", "-i", f"sine=frequency=440:d={seconds}", str(master))
    result = await TimelineRenderService(db_session).process_render_job(job.id, user.id)
    with pytest.raises(ValueError):
        local_input(timeline.spec["source"]["episode_audio"]["url"])
    if frequency == -1:
        assert result.status == "failed"
        assert "incomplete master audio" in result.log["message"]
        return
    assert result.status == "succeeded", result.log
    output = db_session.get(MediaAsset, result.output_asset_id)
    assert output.created_by == user.id
    assert output.file_url.startswith(f"{PREFIX}renders/")
    path = private_file(output.file_url)
    assert path.stat().st_mode & 0o077 == 0
    probe = result.log["render_probe"]
    assert probe["frame_count"] == 48
    assert probe["has_audio"] is (frequency is not None)
    if frequency:
        assert probe["audio_duration_seconds"] == pytest.approx(2, abs=1 / 24)
        # Sample the second shot, where broken concat paths used to lose sound.
        pcm = _ffmpeg(
            "-ss",
            "1.5",
            "-i",
            str(path),
            "-t",
            "0.25",
            "-ac",
            "1",
            "-ar",
            "8000",
            "-f",
            "s16le",
            "-",
        )
        samples = array("h", pcm)
        cycles = sum(a < 0 <= b for a, b in zip(samples, samples[1:]))
        assert cycles * 4 == pytest.approx(frequency, abs=6)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure", ["project", "asset", "scope", "mixed", "traversal", "symlink", "partial"]
)
async def test_private_render_rejects_invalid_source(
    db_session, local_job, failure, tmp_path
):
    user, timeline, job, video, master = local_job
    video.touch()
    master.touch()
    asset = (
        db_session.query(MediaAsset)
        .filter_by(asset_type="audio", created_by=user.id)
        .one()
    )
    if failure == "project":
        timeline.episode.story.user_id = None
        message = "Unauthorized local project"
    elif failure == "asset":
        asset.created_by = None
        message = "unauthorized audio"
    elif failure == "scope":
        asset.extra_metadata = {"timeline_id": timeline.id + 1}
        message = "Wrong timeline"
    elif failure == "partial":
        dialogue = {"track_type": "dialogue", "clips": [{"clip_id": "missing"}]}
        timeline.spec = {
            **timeline.spec,
            "source": {},
            "tracks": [*timeline.spec["tracks"], dialogue],
        }
        message = "Missing dialogue audio: missing"
    else:
        url = "https://example.invalid/master.wav"
        message = "cannot mix"
        if failure != "mixed":
            uploads = tmp_path / "uploads"
            uploads.mkdir()
            (tmp_path / "outside.wav").touch()
            (uploads / "link.wav").symlink_to(tmp_path / "outside.wav")
            url = (
                "/uploads/../outside.wav"
                if failure == "traversal"
                else "/uploads/link.wav"
            )
            asset.file_url = url
            message = "unsafe audio"
        timeline.spec = {**timeline.spec, "source": {"episode_audio": {"url": url}}}
    db_session.commit()
    result = await TimelineRenderService(db_session).process_render_job(job.id, user.id)
    assert result.status == "failed"
    assert message in result.log["message"]
    assert not result.output_asset_id
