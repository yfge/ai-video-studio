"""Verify a first-use music key without any live credentials or network."""

import json
import socket
from unittest.mock import AsyncMock

import aiohttp
import httpx
import pytest
from app.models.task import Task
from app.services import mv_music_access as access
from app.services import mv_soundtrack as songs
from app.services.providers.minimax_provider.h3 import H3Error, H3Provider
from tests.test_mv_production import providers, test_db  # noqa: F401
from tests.test_timeline_api import _bootstrap_episode


@pytest.fixture
def trial(tmp_path, monkeypatch):
    d = tmp_path / "credentials"
    d.mkdir(mode=0o700)
    candidate = d / "candidate"
    candidate.write_text("test-only-music")
    candidate.chmod(0o600)
    monkeypatch.setenv("MV_MUSIC_CREDENTIAL_DIR", str(d))
    return candidate


def test_rejected_or_mismatched_audio_cannot_activate(trial, tmp_path):
    invalid = tmp_path / "invalid.mp3"
    invalid.write_bytes(b"bad song")
    with pytest.raises(access.MusicUnknown):
        access.promote_after_decode(trial, "test-only-music", invalid, 3000)
    assert trial.exists() and not trial.with_name("music-key").exists()


def test_avoid_accidental_shared_key(trial):
    trial.chmod(0o644)
    with pytest.raises(access.MusicError):
        access.music_credential()
    trial.chmod(0o600)
    trial.with_name("music-key").touch(mode=0o600)
    with pytest.raises(access.MusicError):
        access.music_credential()


@pytest.mark.asyncio
async def test_dns_is_not_key_failure_or_unknown_submission(monkeypatch):
    async def no_route(*args, **kwargs):
        raise httpx.ConnectError("test") from socket.gaierror(8, "dns")

    monkeypatch.setattr(songs.MinimaxClient, "post_json", no_route)
    with pytest.raises(access.MusicError, match="无法解析") as caught:
        await songs.compose("test", "lyrics", "style")
    assert not isinstance(caught.value, access.MusicUnknown)
    error = aiohttp.ClientConnectorError(None, socket.gaierror(8, "dns"))
    monkeypatch.setattr(aiohttp.ClientSession, "_request", AsyncMock(side_effect=error))
    h3 = H3Provider("test")
    try:
        with pytest.raises(H3Error, match="无法解析"):
            await h3.check_plan()
    finally:
        await h3.close()


@pytest.mark.asyncio
async def test_unknown_status_blocks_retry(monkeypatch):
    monkeypatch.setattr(
        songs.MinimaxClient,
        "post_json",
        AsyncMock(side_effect=httpx.ReadTimeout("timeout")),
    )
    with pytest.raises(access.MusicUnknown):
        await songs.compose("test", "lyrics", "style")


def test_trial_uses_separate_key_and_keeps_first_master(
    trial, client, db_session, providers, monkeypatch  # noqa: F811
):
    codex, music, h3 = providers
    observed = []

    async def post(self, *args, **kwargs):
        assert self.api_key == "test-only-music"
        assert args[0] == "/music_generation"
        observed.append("music")
        return await music(*args, **kwargs)

    monkeypatch.setattr(songs.MinimaxClient, "post_json", post)

    def subscription():
        assert trial.with_name("music-key").exists()
        observed.append("subscription")
        return "offline"

    monkeypatch.setattr(songs, "subscription", subscription)
    episode, script = _bootstrap_episode(db_session)
    url = f"/api/v1/episodes/{episode.id}/mv-productions"
    draft = dict(
        script_id=script.id,
        title="抵达",
        lyrics="安静的河",
        brief="水面",
        music_prompt="慢歌",
    )
    first = client.post(url, json=draft).json()
    assert first["completed_shots"] == 1 and first["status"] == "failed", first
    assert observed == ["music", "subscription"]
    assert not trial.exists() and access.music_credential() == ("test-only-music", None)
    tid = first["task_id"]
    row = db_session.get(Task, tid)
    assert "test-only-music" not in row.parameters
    assert "test-only-music" not in json.dumps(first)
    assert client.post(f"{url}/{tid}/resume").json()["status"] == "completed"
    assert len(h3.submissions) == 4
    music.assert_awaited_once()
    codex.generate_text.assert_awaited_once()
