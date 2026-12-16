"""Open or create a local Compose project using the normal Studio MV endpoint."""

import hashlib
import sys
from pathlib import Path
from urllib.parse import quote

import httpx
from app.core.database import SessionLocal
from app.models.script import Episode
from app.repositories.script_repository import ScriptRepository
from app.repositories.user_repository import UserRepository
from app.schemas.single_video_project import SingleVideoProjectRequest
from app.services.mv_production import MVBrief
from app.services.single_video_project_service import create_single_video_project


def credentials(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    data = dict(line.split("：", 1) for line in lines if line)
    return {"username": data["用户名"], "password": data["密码"]}


def _login(client, auth):
    endpoint = "/api/v1/auth"
    response = client.post(endpoint + "/login", data=auth)
    if response.status_code == 401:
        client.post(
            endpoint + "/register",
            json={**auth, "email": "mv-editor-local@example.com"},
        ).raise_for_status()
        response = client.post(endpoint + "/login", data=auth)
    response.raise_for_status()
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
    me = client.get(endpoint + "/me")
    me.raise_for_status()
    return me.json()["id"]


def _project(db, user_id, draft):
    key = hashlib.sha256(draft.model_dump_json().encode()).hexdigest()
    user = UserRepository(db).get_by_id(user_id)
    project = create_single_video_project(
        db,
        user,
        SingleVideoProjectRequest(
            title=draft.title,
            prompt=draft.brief,
            aspect_ratio="16:9",
            start_generation=False,
        ),
        request_key="mv-" + key[:32],
    )
    # Serialize first launch and reopen the same script after container restarts.
    episode = db.get(
        Episode, project.episode_id, populate_existing=True, with_for_update=True
    )
    meta = episode.extra_metadata or {}
    script_id = meta.get("mv_script_id")
    if not script_id:
        script = ScriptRepository(db).create(
            episode_id=episode.id,
            episode_business_id=episode.business_id,
            title=draft.title,
            content=draft.lyrics,
            scenes=[],
            dialogues=[],
            tags=["MV"],
        )
        db.flush()
        script_id = script.id
        episode.extra_metadata = {
            **meta,
            "mv_script_id": script_id,
            "script_id": script_id,
        }
        episode.story.extra_metadata = {
            **(episode.story.extra_metadata or {}),
            "script_id": script_id,
        }
    db.commit()
    return project.episode_id, script_id


def launch(client, db, auth, draft, *, receipt=None):
    uid = _login(client, auth)
    eid, sid = _project(db, uid, draft)
    base = f"/api/v1/episodes/{eid}/mv-productions"
    previous = None
    if receipt is not None:
        check = client.get(base + "/latest", params={"script_id": sid})
        check.raise_for_status()
        previous = check.json()
    response = client.post(
        base,
        json={**draft.model_dump(), "script_id": sid},
    )
    response.raise_for_status()
    if receipt is not None:
        task = response.json()
        tid = int(task["task_id"])
        # Resume only an existing, definitely unsent request on an explicit relaunch.
        # The resume API also rejects unconfirmed charges and concurrent workers.
        if (
            previous
            and previous.get("task_id") == tid
            and previous.get("status") == task["status"] == "failed"
            and previous.get("error") == task.get("error")
            and (task.get("error") or "").startswith("无法解析 ")
        ):
            client.post(f"{base}/{tid}/resume").raise_for_status()
        receipt.update(uid=uid, tid=tid)
    workspace = f"/episodes/{eid}/workspace?tab=timeline&scriptId={sid}"
    return "http://127.0.0.1:41837/login?next=" + quote(workspace, safe="")


def main(receipt=None):
    auth = credentials(Path("/run/secrets/mv_login"))
    draft = MVBrief.model_validate_json(Path("/run/secrets/mv_draft").read_bytes())
    with httpx.Client(
        base_url="http://127.0.0.1:8000", trust_env=False, timeout=60
    ) as client, SessionLocal() as db:
        return launch(client, db, auth, draft, receipt=receipt)


if __name__ == "__main__":
    try:
        receipt = {} if sys.argv[1:] == ["--deliver"] else None
        print(main(receipt), flush=True)
        if receipt:
            from app.services.mv_delivery import follow

            if not follow(SessionLocal, **receipt, root=Path("/run/mv_delivery")):
                sys.exit(2)
    except Exception:
        print("请检查本机工作室、账户及创作配置。", file=sys.stderr)
        sys.exit(1)
