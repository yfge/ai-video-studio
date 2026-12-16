"""Compose bootstrap, optional shot lists and local soundtrack isolation."""

import hashlib
import json
import secrets

import pytest
from app.models.script import Episode, Script
from app.models.task import Task
from app.models.timeline import MediaAsset, Timeline
from app.mv_launch import launch
from app.services.mv_production import MVBrief
from app.services.mv_soundtrack import MusicError, compose
from fastapi.testclient import TestClient
from main import app
from pydantic import ValidationError
from sqlalchemy import select
from tests.test_mv_production import _plan, providers, test_db  # noqa: F401


def _draft():
    plan = json.loads(_plan())
    plan["shots"] *= 2
    return dict(
        title="渡口",
        lyrics="河水流过芦苇",
        brief="河岸",
        music_prompt="民谣",
        direction=plan,
    )


@pytest.mark.parametrize("invalid", ("partial", "scene", "cast", "operation"))
def test_reject_incomplete_or_invalid_board(invalid):
    draft = _draft()
    shots = draft["direction"]["shots"]
    if invalid == "partial":
        shots.pop()
    elif invalid == "operation":
        shots[0]["prompt"] = "推近 https://example.com"
    elif invalid == "scene":
        shots[0]["scene"] = 3
    else:
        shots[0]["cast"] = [1, 1]
    with pytest.raises(ValidationError):
        MVBrief(**draft)


@pytest.mark.asyncio
async def test_never_fall_back_if_local_music_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("MV_LOCAL_MUSIC_DIR", str(tmp_path))
    with pytest.raises(MusicError, match="本机"):
        await compose("offline", "一", "二")


def test_launch_reopens_and_renders_all_sheets(
    db_session, providers, monkeypatch, tmp_path  # noqa: F811
):
    codex, music, h3 = providers
    draft = MVBrief(**_draft())
    monkeypatch.setenv("MV_LOCAL_MUSIC_DIR", str(tmp_path))
    key = hashlib.sha256(
        (draft.lyrics + "\n" + draft.music_prompt).encode()
    ).hexdigest()
    (tmp_path / (key + ".mp3")).write_bytes(
        bytes.fromhex(music.return_value["data"]["audio"])
    )
    auth = {"username": "offline_editor", "password": secrets.token_hex(24)}
    client = TestClient(app)
    url = launch(client, db_session, auth, draft)
    assert url.startswith("http://127.0.0.1:41837/login?next=")
    assert launch(client, db_session, auth, draft) == url
    assert len(db_session.scalars(select(Task)).all()) == 1
    episode = db_session.scalars(select(Episode)).one()
    script = db_session.scalars(select(Script)).one()
    assert script.content == draft.lyrics
    base = f"/api/v1/episodes/{episode.id}/mv-productions"
    status = client.get(base + "/latest", params={"script_id": script.id}).json()
    assert status["total_shots"] == 8 and status["completed_shots"] == 1, status
    assert status["plan"] == draft.direction
    client2 = TestClient(app)
    assert client2.get(
        base + "/latest", params={"script_id": script.id}
    ).status_code in (401, 403)
    result = client.post(base + f"/{status['task_id']}/resume").json()
    assert result["status"] == "completed", result
    codex.generate_text.assert_not_awaited()
    music.assert_not_awaited()
    assert codex.generate_image.await_count == 7
    assert len(h3.submissions) == 8
    db_session.rollback()
    spec = db_session.scalars(select(Timeline)).one().spec
    grid = spec["support_views"]["storyboard_grid"]
    assert len(grid["sheets"]) == 2 and len(grid["panels"]) == 8
    assert grid["sheets"][0]["media_asset_id"] != grid["sheets"][1]["media_asset_id"]
    for i, clip in enumerate(spec["tracks"][0]["clips"]):
        ref = clip["source_refs"]["grid_storyboard_panel"]
        assert ref["sheet_media_asset_id"] == grid["sheets"][i // 4]["media_asset_id"]
        assert ref["panel_id"] == f"grid_panel_{i+1:03d}"
    audio = db_session.scalars(
        select(MediaAsset).where(MediaAsset.asset_type == "audio")
    ).one()
    assert audio.extra_metadata["provider"] == "minimax-music3-mlx"
