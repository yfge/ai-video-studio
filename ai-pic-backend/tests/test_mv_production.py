"""Run the real eager Studio workers against synthetic, offline provider responses."""

import base64
import json
import shutil
import subprocess
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from app.core import database
from app.core.config import settings
from app.models.script import StoryCharacter
from app.models.story_structure import Environment, Scene
from app.models.task import Task, TaskStatus
from app.models.timeline import (
    MediaAsset,
    RenderJob,
    Timeline,
    TimelineClipAsset,
    TimelineRevision,
)
from app.models.virtual_ip import VirtualIP, VirtualIPEnvironment
from app.services import mv_direction, mv_soundtrack
from app.services.mv_assets import PREFIX, private_file
from app.services.providers.minimax_provider.h3 import H3Provider
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from tests.test_timeline_api import _bootstrap_episode


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    # The API and each eager Celery invocation open separate sessions.
    engine = create_engine(
        f"sqlite:///{tmp_path / 'studio.db'}", connect_args={"check_same_thread": False}
    )
    factory = sessionmaker(bind=engine, autoflush=False)
    database.Base.metadata.create_all(engine)
    monkeypatch.setattr(database, "SessionLocal", factory)
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    try:
        yield factory
    finally:
        engine.dispose()


def _media(folder, name, source, *options):
    path = folder / name
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", source]
    subprocess.run([*cmd, *options, str(path)], check=True, timeout=30)
    return path.read_bytes()


def _plan():
    return json.dumps(
        dict(
            reference_prompt="暖色逆光，水彩质感",
            characters=[
                dict(name=n, prompt=n + "，身穿雨衣") for n in ("旅人", "向导")
            ],
            scenes=[
                dict(name=n, prompt=n + "，岸边有芦苇")
                for n in ("渡口", "河滩", "码头")
            ],
            shots=[
                dict(name=f"镜头{i}", prompt="从芦苇推近水面", scene=i % 3, cast=c)
                for i, c in enumerate(([0], [1], [], [0, 1]))
            ],
        ),
        ensure_ascii=False,
    )


def _codex(monkeypatch, png):
    url = "data:image/png;base64," + base64.b64encode(png).decode()
    provider = SimpleNamespace(
        default_model="stub",
        generate_text=AsyncMock(
            return_value=SimpleNamespace(success=True, data=_plan())
        ),
        generate_image=AsyncMock(
            return_value=SimpleNamespace(success=True, data={"images": [url]})
        ),
    )

    @asynccontextmanager
    async def codex(stage):
        yield provider

    monkeypatch.setattr(mv_direction, "_codex", codex)
    return provider


def _h3(monkeypatch, mp4):
    calls = SimpleNamespace(submissions=[], downloads=[])

    async def request(self, path, payload=None):
        if path.endswith("remains_percent"):
            pool = dict(
                model_name="general",
                current_weekly_status=1,
                current_weekly_used_percent="0%",
                current_weekly_total_percent="100%",
            )
            return dict(base_resp={"status_code": 0}, model_remains=[pool])
        if path == "/v2/video_generation":
            calls.submissions.append(json.loads(payload))
            return {"task_id": f"shot{len(calls.submissions)}"}
        tid = path.rsplit("/", 1)[1]
        return {
            "task": dict(
                id=tid,
                status="succeeded",
                content={"url": f"https://test.minimax.cn/{tid}"},
            )
        }

    async def chunks(size):
        yield mp4[12:]

    @asynccontextmanager
    async def get(self, url, **kwargs):
        calls.downloads.append(url.name)
        # Lose the second video once, after the upstream ID has been checkpointed.
        status = 503 if len(calls.downloads) == 2 else 200
        stream = SimpleNamespace(
            readexactly=AsyncMock(return_value=mp4[:12]), iter_chunked=chunks
        )
        yield SimpleNamespace(status=status, content_length=len(mp4), content=stream)

    monkeypatch.setattr(H3Provider, "_request", request)
    monkeypatch.setattr("aiohttp.ClientSession.get", get)
    return calls


@pytest.fixture
def providers(tmp_path, monkeypatch):
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("FFmpeg and FFprobe required")
    png = _media(tmp_path, "sheet.png", "testsrc2=s=1024x576", "-frames:v", "1")
    mp3 = _media(tmp_path, "song.mp3", "sine=frequency=440:d=3", "-c:a", "libmp3lame")
    mp4 = _media(tmp_path, "shot.mp4", "testsrc2=s=160x90:r=24:d=4", "-c:v", "libx264")
    music = AsyncMock(return_value={"data": {"audio": mp3.hex(), "status": 2}})
    monkeypatch.setattr(mv_soundtrack, "subscription", lambda: "offline")
    monkeypatch.setattr(mv_soundtrack.MinimaxClient, "post_json", music)
    return _codex(monkeypatch, png), music, _h3(monkeypatch, mp4)


def _check_cast_and_grid(db, state):
    def ids(model):
        return set(db.scalars(select(model.id)))

    roles = [a["record_id"] for a in state["art"][:2]]
    sets = [a["record_id"] for a in state["art"][2:5]]
    assert ids(VirtualIP) == set(roles) and len(ids(StoryCharacter)) == 2
    assert ids(Environment) == set(sets) and len(ids(Scene)) == 3
    assert len(ids(VirtualIPEnvironment)) == 6
    spec = db.scalars(select(Timeline)).one().spec
    assert db.scalars(select(TimelineRevision)).one().spec == spec
    grid = spec["support_views"]["storyboard_grid"]
    sheet = state["art"][5]["asset_id"]
    assert grid["sheet"]["media_asset_id"] == sheet
    assert len(grid["panels"]) == 4
    links = db.scalars(select(TimelineClipAsset)).all()
    assert sum(link.media_asset_id == sheet for link in links) == 4
    video, bgm = spec["tracks"]
    assert len(video["clips"]) == 4
    assert bgm["clips"][0]["end_ms"] == spec["duration_ms"] == state["length"]
    for i, clip in enumerate(video["clips"]):
        refs = clip["source_refs"]
        assert refs["h3_task_id"] == f"shot{i+1}"
        assert refs["environment_id"] == sets[i % 3]
        assert refs["virtual_ip_ids"] == [
            roles[k] for k in state["plan"]["shots"][i]["cast"]
        ]
        assert refs["grid_storyboard_panel"]["sheet_media_asset_id"] == sheet
        assert (
            refs["grid_storyboard_panel"]["panel_id"] == grid["panels"][i]["panel_id"]
        )


def _check_export(db, client, task, state):
    job = db.scalars(select(RenderJob)).one()
    assert job.status == "succeeded" and job.id == state["render_job_id"]
    assert job.timeline_id == state["timeline_id"]
    asset = db.get(MediaAsset, job.output_asset_id)
    assert asset.file_url == task.result_file_path
    assert asset.file_url.startswith(PREFIX + "renders/")
    assert (
        client.get(asset.file_url).content == private_file(asset.file_url).read_bytes()
    )
    probe = job.log["render_probe"]
    assert (probe["width"], probe["height"], probe["fps"]) == (1280, 720, 24)
    assert probe["frame_count"] == round(state["length"] * 24 / 1000)
    assert probe["audio_duration_seconds"] == pytest.approx(
        state["length"] / 1000, abs=1 / 24
    )


def test_resume_after_download_preserves_provider_ids_and_exports(
    client, db_session, providers
):
    codex, music, h3 = providers
    episode, script = _bootstrap_episode(db_session)
    url = f"/api/v1/episodes/{episode.id}/mv-productions"
    draft = dict(
        script_id=script.id,
        title="渡口",
        lyrics="河水流过芦苇",
        brief="两位旅人在渡口相遇",
        music_prompt="轻快民谣",
    )
    response = client.post(url, json=draft)
    assert response.status_code == 200, response.text
    first = response.json()
    assert first["status"] == "failed" and first["completed_shots"] == 1, first
    tid = first["task_id"]
    task = db_session.get(Task, tid)
    assert json.loads(task.parameters)["provider_tasks"] == {"0": "shot1", "1": "shot2"}
    assert client.post(url, json=draft).json()["task_id"] == tid
    assert len(h3.submissions) == 2
    resumed = client.post(f"{url}/{tid}/resume")
    assert resumed.status_code == 200, resumed.text
    result = resumed.json()
    assert result["status"] == "completed" and result["completed_shots"] == 4, result
    latest = client.get(url + "/latest", params={"script_id": script.id})
    assert latest.json() == result
    assert client.post(f"{url}/{tid}/resume").json() == result
    assert h3.downloads == ["shot1", "shot2", "shot2", "shot3", "shot4"]
    assert [len(item["content"]) - 1 for item in h3.submissions] == [3, 3, 2, 4]
    assert all(item["model"] == "MiniMax-H3" for item in h3.submissions)
    assert all(item["generate_audio"] is False for item in h3.submissions)
    music.assert_awaited_once()
    assert music.await_args.args[1]["lyrics"] == draft["lyrics"]
    codex.generate_text.assert_awaited_once()
    assert codex.generate_image.await_count == 6
    assert len(codex.generate_image.await_args.kwargs["reference_images"]) == 5
    db_session.refresh(task)
    assert task.status == TaskStatus.COMPLETED
    state = json.loads(task.parameters)
    assert all(client.get(a["url"]).status_code == 200 for a in state["art"])
    _check_cast_and_grid(db_session, state)
    _check_export(db_session, client, task, state)
