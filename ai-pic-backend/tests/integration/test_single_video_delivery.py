from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from app.core.celery_app import celery_app
from app.models.script import Episode, Story
from app.models.single_video_creation import SingleVideoCreation
from app.models.task import Task, TaskStatus
from app.repositories.single_video_creation_repository import (
    SingleVideoCreationRepository,
)
from app.services.single_video_dispatch import deliver_single_video_task


def test_repeat_create_and_redis_recovery_use_one_task(
    client, db_session, monkeypatch, mock_ai_service
):
    monkeypatch.setattr(celery_app.conf, "task_always_eager", False)
    attempts = []
    monkeypatch.setattr(
        "app.api.v1.endpoints.stories.single_video.try_deliver_single_video",
        attempts.append,
    )
    key = uuid4().hex
    path = "/api/v1/stories/single-video"
    headers = {"Idempotency-Key": key}
    body = {"title": "星禾", "prompt": "推开窗，迎接晨光"}
    with monkeypatch.context() as missing_provider:
        missing_provider.setattr(mock_ai_service, "ai_manager", None)
        assert client.post(path, json=body, headers=headers).status_code == 503
        assert all(
            db_session.query(model).count() == 0
            for model in (Story, Episode, Task, SingleVideoCreation)
        )
        assert attempts == []

    first = client.post(path, json=body, headers=headers)
    retry = client.post(path, json=body, headers=headers)
    assert first.status_code == retry.status_code == 201
    assert first.json() == retry.json()
    assert (
        client.post(path, json={**body, "title": "另一条"}, headers=headers).status_code
        == 409
    )
    assert all(
        db_session.query(model).count() == 1
        for model in (Story, Episode, Task, SingleVideoCreation)
    )

    task_id = first.json()["task_id"]
    assert attempts == [task_id, task_id]
    repo = SingleVideoCreationRepository(db_session)
    assert repo.due_task_ids(10) == [task_id]

    def unavailable(_):
        raise ConnectionError("broker unavailable")

    monkeypatch.setattr(
        "app.services.single_video_dispatch.generate_single_video_script.delay",
        unavailable,
    )
    with pytest.raises(ConnectionError):
        deliver_single_video_task(db_session, task_id)
    creation = db_session.query(SingleVideoCreation).one()
    assert creation.dispatch_after is not None
    assert db_session.get(Task, task_id).status == TaskStatus.PENDING

    creation.dispatch_after = datetime.utcnow() - timedelta(seconds=1)
    db_session.commit()
    sent = []
    monkeypatch.setattr(
        "app.services.single_video_dispatch.generate_single_video_script.delay",
        sent.append,
    )
    deliver_single_video_task(db_session, task_id)
    deliver_single_video_task(db_session, task_id)
    assert sent == [task_id]
    assert repo.claim_for_worker(task_id, creation.user_id)
    assert not repo.claim_for_worker(task_id, creation.user_id)
    assert db_session.get(Task, task_id).status == TaskStatus.PROCESSING
    assert creation.dispatch_after is None
    # A different creation intent may reuse the same title and prompt.
    other = client.post(path, json=body, headers={"Idempotency-Key": uuid4().hex})
    assert (
        other.status_code == 201
        and other.json()["episode_id"] != first.json()["episode_id"]
    )


def test_eager_publish_failure_returns_committed_project(
    client, db_session, monkeypatch, mock_ai_service
):
    def fail(_):
        raise ConnectionError("broker unavailable")

    monkeypatch.setattr(
        "app.services.single_video_dispatch.generate_single_video_script.delay", fail
    )
    response = client.post(
        "/api/v1/stories/single-video", json={"title": "重试", "prompt": "雨过天晴"}
    )
    assert response.status_code == 201
    assert response.json()["task_status"] == "failed"
    assert db_session.query(SingleVideoCreation).one().dispatch_after is None
