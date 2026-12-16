"""Synthetic multipart MV imports through FastAPI and SQLite with real FFprobe."""

import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest
from app.core.config import settings
from app.core.middleware import get_current_active_user
from app.models.timeline import (
    MediaAsset,
    Timeline,
    TimelineClipAsset,
    TimelineRevision,
)
from app.services.mv_assets import private_file, private_root
from tests.test_timeline_api import _bootstrap_episode


@pytest.fixture
def inputs(tmp_path, monkeypatch, client, db_session):
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("MV integration requires ffmpeg and ffprobe")
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    episode, script = _bootstrap_episode(db_session)
    route = f"/api/v1/episodes/{episode.id}/timelines/import-mv"
    video = tmp_path / "source.mp4"
    music = tmp_path / "mix.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=128x96:r=24:d=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-map",
            "0:v",
            "-c:v",
            "libx264",
            str(video),
            "-map",
            "1:a",
            str(music),
        ],
        check=True,
    )
    files = [
        ("clips", ("source.mp4", video.read_bytes(), "video/mp4")),
        ("clips", ("copy.mp4", video.read_bytes(), "video/mp4")),
        ("music", ("mix.wav", music.read_bytes(), "audio/wav")),
        (
            "captions",
            ("cue.srt", b"1\n00:00:00,020 --> 00:00:01,100\nTest\n", "text/plain"),
        ),
    ]
    return route, {"script_id": script.id, "title": "Test cut"}, files


def test_import_is_editable_private_and_creates_new_revisions(
    client, db_session, inputs
):
    route, data, files = inputs
    data["manifest"] = json.dumps(
        {
            "fps": 24,
            "resolution": "128x96",
            "shots": [{"name": "Opening", "duration_ms": 750}, {"name": "Cut"}],
        }
    )
    response = client.post(route, data=data, files=files)
    assert response.status_code == 200, response.text
    item = response.json()
    spec = item["spec"]
    assert spec["timeline_id"] == item["id"]
    assert item["version"] == spec["version"] == 1
    assert spec["duration_ms"] == 1750
    video, bgm, subtitle = spec["tracks"]
    assert video["clips"][0]["text"] == "Opening"
    assert video["clips"][1]["start_ms"] == 750
    assert bgm["clips"][0]["asset_ref"] == spec["source"]["episode_audio"]
    assert subtitle["clips"][0]["text"] == "Test"
    assert db_session.query(TimelineRevision).one().spec == spec
    assert db_session.query(TimelineClipAsset).count() == 3
    assets = db_session.query(MediaAsset).all()
    assert len(assets) == 4
    assert all(a.extra_metadata["timeline_id"] == item["id"] for a in assets)
    url = video["clips"][0]["asset_ref"]["url"]
    assert url.startswith("/api/v1/mv-assets/") and "source.mp4" not in url
    assert private_file(url).is_relative_to(private_root())
    partial = client.get(url, headers={"Range": "bytes=0-7"})
    assert partial.status_code == 206
    assert partial.content == files[0][1][1][:8]
    second = client.post(route, data=data, files=files)
    assert second.json()["id"] != item["id"]
    assert db_session.query(Timeline).count() == 2


@pytest.mark.parametrize("failure", ["file", "duration", "caption", "mismatch"])
def test_invalid_import_rolls_back_rows_and_files(client, db_session, inputs, failure):
    route, data, files = inputs
    if failure == "file":
        files[1] = ("clips", ("broken.mp4", b"invalid", "video/mp4"))
    elif failure == "duration":
        data["manifest"] = '{"shots":[{},{"duration_ms":9999}]}'
    elif failure == "caption":
        files[-1] = ("captions", ("bad.srt", b"invalid", "text/plain"))
    else:
        data["manifest"] = '{"shots":[{}]}'
    response = client.post(route, data=data, files=files)
    assert response.status_code == 422, response.text
    assert not list(private_root().iterdir())
    assert (
        db_session.query(Timeline).count() == db_session.query(MediaAsset).count() == 0
    )


def test_non_owner_cannot_import_or_read(client, inputs):
    route, data, files = inputs
    response = client.post(route, data=data, files=files[:2])
    assert response.status_code == 200, response.text
    url = response.json()["spec"]["tracks"][0]["clips"][0]["asset_ref"]["url"]
    overrides = client.app.dependency_overrides
    overrides[get_current_active_user] = lambda: SimpleNamespace(id=9999)
    assert client.get(url).status_code == 404
    assert client.get(url + "?poster=1").status_code == 404
    assert client.post(route, data=data, files=files).status_code == 404
    del overrides[get_current_active_user]
    assert client.get(url).status_code in (401, 403)
    assert client.get(url + "?poster=1").status_code in (401, 403)
    assert client.post(route, data=data, files=files).status_code in (401, 403)
    assert client.get(url.removeprefix("/api/v1")).status_code == 404
    assert client.get(url.replace("/api/v1/", "/uploads/")).status_code == 404


def test_poster_is_private_jpeg_and_reuses_decoded_frame(client, inputs, monkeypatch):
    route, data, files = inputs
    spec = client.post(route, data=data, files=files).json()["spec"]
    url = spec["tracks"][0]["clips"][0]["asset_ref"]["url"]
    poster = client.get(url + "?poster=1")
    assert poster.status_code == 200
    assert poster.headers["content-type"] == "image/jpeg"
    assert "no-store" in poster.headers["cache-control"]
    assert poster.content.startswith(b"\xff\xd8")
    size = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-of",
            "csv=p=0",
            "-show_entries",
            "stream=width,height",
            "-f",
            "mjpeg",
            "pipe:0",
        ],
        input=poster.content,
    )
    assert size.strip() == b"640,480"
    assert client.get(url.removesuffix(".mp4") + ".poster.jpg").status_code == 404
    audio_url = spec["source"]["episode_audio"]["url"]
    assert client.get(audio_url + "?poster=1").status_code == 404
    monkeypatch.setattr(
        "app.services.mv_poster._frame", lambda *_: pytest.fail("unexpected decode")
    )
    assert client.get(url + "?poster=1").content == poster.content
    overrides = client.app.dependency_overrides
    overrides[get_current_active_user] = lambda: SimpleNamespace(id=9999)
    assert client.get(url + "?poster=1").status_code == 404


def test_poster_timeout_does_not_cache_failure(client, inputs, monkeypatch):
    route, data, files = inputs
    spec = client.post(route, data=data, files=files[:1]).json()["spec"]
    url = spec["tracks"][0]["clips"][0]["asset_ref"]["url"]

    def timeout(args, **kwargs):
        assert args[args.index("-protocol_whitelist") + 1] == "file"
        assert args[args.index("-f") + 1] == "mov"
        assert 0 < kwargs["timeout"] <= 10
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    with monkeypatch.context() as patch:
        patch.setattr("app.services.mv_poster.subprocess.check_output", timeout)
        assert client.get(url + "?poster=1").status_code == 504
    assert client.get(url + "?poster=1").status_code == 200
