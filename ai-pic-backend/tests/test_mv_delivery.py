"""Local Compose delivery uses the existing Studio renderer and ownership checks."""

import json
import secrets
import socket
from unittest.mock import AsyncMock

import httpx
import pytest
from app.mv_launch import launch
from app.services import mv_delivery, mv_soundtrack
from app.services.mv_production import MVBrief
from fastapi.testclient import TestClient
from main import app
from tests.test_mv_draft import _draft
from tests.test_mv_production import providers, test_db  # noqa: F401


def test_resume_unsent_dns_then_verify_delivery(
    db_session, test_db, providers, tmp_path, monkeypatch  # noqa: F811
):
    client = TestClient(app)
    draft = MVBrief(**_draft())
    auth = {"username": "offline_delivery", "password": secrets.token_hex(24)}
    receipt = {}

    async def unsent(*args, **kwargs):
        raise httpx.ConnectError("dns") from socket.gaierror(8, "test")

    with monkeypatch.context() as m:
        m.setattr(mv_soundtrack.asyncio, "sleep", AsyncMock())
        m.setattr(mv_soundtrack.MinimaxClient, "post_json", unsent)
        url = launch(client, db_session, auth, draft, receipt=receipt)
    assert not mv_delivery.follow(test_db, **receipt, root=tmp_path)
    status = tmp_path / "status.json"
    assert json.loads(status.read_text())["failure"] == "dns"
    original = receipt.copy()
    assert launch(client, db_session, auth, draft, receipt=receipt) == url
    assert original == receipt
    assert not mv_delivery.follow(test_db, **receipt, root=tmp_path)
    assert json.loads(status.read_text())["completed_shots"] == 1
    # Another launch after a failed download must not resubmit or resume it.
    launch(client, db_session, auth, draft, receipt=receipt)
    assert not mv_delivery.follow(test_db, **receipt, root=tmp_path)
    from app.repositories.mv_task_repository import MVTaskRepository
    from app.services.mv_production import params

    with test_db() as db:
        task = MVTaskRepository(db).get_user_task(
            task_id=receipt["tid"], user_id=receipt["uid"]
        )
        eid = params(task)["episode_id"]
    result = client.post(
        f"/api/v1/episodes/{eid}/mv-productions/{receipt['tid']}/resume"
    )
    assert result.json()["status"] == "completed", result.json().get("error")
    with pytest.raises(ValueError):
        mv_delivery.follow(test_db, receipt["uid"] + 1, receipt["tid"], tmp_path)
    assert not list(tmp_path.glob("mv-*.mp4"))
    assert mv_delivery.follow(test_db, **receipt, root=tmp_path)
    data = json.loads(status.read_text())
    assert data["completed_shots"] == data["total_shots"] == 8
    assert (tmp_path / data["file"]).read_bytes()[4:8] == b"ftyp"
    assert (
        draft.lyrics not in status.read_text()
        and auth["password"] not in status.read_text()
    )
    assert mv_delivery.follow(test_db, **receipt, root=tmp_path)
    assert len(list(tmp_path.glob("mv-*.mp4"))) == 1
    providers[1].assert_awaited_once()


def test_no_partial_delivery(tmp_path):
    with pytest.raises(ValueError):
        mv_delivery._write(tmp_path, "movie.mp4", [b"partial"], "0" * 64)
    assert not list(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_transient_dns_recovery_does_not_retry_an_uncertain_post(monkeypatch):
    dns = httpx.ConnectError("offline")
    dns.__cause__ = socket.gaierror(8, "test")
    response = {"data": {"audio": "0123", "status": 2}}
    post = AsyncMock(
        side_effect=[dns, response, httpx.ReadTimeout("timeout"), response]
    )
    delay = AsyncMock()
    monkeypatch.setattr(mv_soundtrack.MinimaxClient, "post_json", post)
    monkeypatch.setattr(mv_soundtrack.asyncio, "sleep", delay)
    assert await mv_soundtrack.compose("test", "line", "style") == bytes.fromhex("0123")
    with pytest.raises(mv_soundtrack.MusicUnknown):
        await mv_soundtrack.compose("test", "line", "style")
    assert post.await_count == 3
    delay.assert_awaited_once_with(1)
