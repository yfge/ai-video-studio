from __future__ import annotations

import hashlib
import logging
import math
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.core.celery_app import celery_app
from app.core.exceptions import ConflictError
from app.models.script import Episode
from app.models.single_video_creation import SingleVideoCreation
from app.models.task import Task
from app.models.user import User
from app.repositories.single_video_creation_repository import (
    SingleVideoCreationRepository,
)
from app.schemas.production_canvas import ProductionCanvasResolvedContext
from app.schemas.single_video_project import (
    SingleVideoProjectRequest,
    SingleVideoProjectResponse,
)
from app.services.script.generation_queue import prepare_script_generation_task
from app.services.script.provider_readiness import require_script_provider
from app.services.single_video_dispatch import deliver_single_video_task
from app.services.single_video_generation import build_single_video_script_request
from app.services.single_video_hierarchy import create_single_video_hierarchy
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class ResolvedSingleVideoSpec:
    duration_seconds: int
    duration_minutes: int
    aspect_ratio: str


def _project_metadata(
    request: SingleVideoProjectRequest,
    *,
    spec: ResolvedSingleVideoSpec,
    episode_id: int | None = None,
    task_id: int | None = None,
) -> dict:
    return {
        "creation_mode": "single_video",
        "system_managed_hierarchy": True,
        "source": "single_video_project",
        "brief": {
            "prompt": request.prompt,
            "style": request.style,
            "duration_seconds": spec.duration_seconds,
            "duration_minutes": spec.duration_minutes,
            "aspect_ratio": spec.aspect_ratio,
        },
        **({"episode_id": episode_id} if episode_id else {}),
        **({"script_task_id": task_id} if task_id else {}),
        **({"virtual_ip_id": request.virtual_ip_id} if request.virtual_ip_id else {}),
        **(
            {"environment_id": request.environment_id} if request.environment_id else {}
        ),
    }


def create_single_video_project(
    db: Session,
    user: User,
    request: SingleVideoProjectRequest,
    *,
    request_key: str | None = None,
) -> SingleVideoProjectResponse:
    key = request_key or uuid4().hex
    digest = hashlib.sha256(request.model_dump_json().encode()).hexdigest()
    creations = SingleVideoCreationRepository(db)
    user_id = int(user.id)
    existing = creations.get(user_id, key)
    if existing is not None:
        return _creation_response(db, existing, request, digest)
    try:
        creation = _prepare_creation(db, user, request, key, digest)
        db.commit()
    except IntegrityError:
        db.rollback()
        # A concurrent retry may have committed the same request first.
        existing = creations.get(user_id, key)
        if existing is None:
            raise
        return _creation_response(db, existing, request, digest)
    except Exception:
        db.rollback()
        raise

    if creation.task_id is not None and celery_app.conf.task_always_eager:
        # Lite mode has no beat service. Run only after the project is committed.
        try:
            deliver_single_video_task(db, creation.task_id)
        except Exception:
            db.rollback()
            logging.getLogger(__name__).exception("Eager single-video delivery failed")
            creations.fail_eager_delivery(creation.task_id, user_id)
    return _creation_response(db, creation, request, digest)


def _prepare_creation(
    db: Session, user: User, request: SingleVideoProjectRequest, key: str, digest: str
) -> SingleVideoCreation:
    if request.start_generation:
        require_script_provider("production", None)
    spec = _resolve_project_spec(request)
    story, episode = create_single_video_hierarchy(
        db, user, request, spec.duration_minutes, spec.aspect_ratio
    )
    task = None
    if request.start_generation:
        task = prepare_script_generation_task(
            db,
            user,
            build_single_video_script_request(
                episode_id=int(episode.id),
                prompt=request.prompt,
                duration_seconds=spec.duration_seconds,
                aspect_ratio=spec.aspect_ratio,
                style=request.style,
            ),
            title=f"生成单条视频剧本 - {request.title}",
            description="单条视频项目的剧本与 Timeline 生成",
            prompt=request.prompt,
            target_business_id=episode.business_id,
        )
    metadata = _project_metadata(
        request, spec=spec, episode_id=episode.id, task_id=task.id if task else None
    )
    story.extra_metadata = metadata
    episode.extra_metadata = metadata
    creation = SingleVideoCreation(
        user_id=user.id,
        request_key=key,
        request_hash=digest,
        episode_id=episode.id,
        task_id=task.id if task else None,
        dispatch_after=datetime.utcnow() if task else None,
    )
    db.add(creation)
    return creation


def _creation_response(
    db: Session,
    creation: SingleVideoCreation,
    request: SingleVideoProjectRequest,
    digest: str,
) -> SingleVideoProjectResponse:
    if creation.request_hash != digest:
        raise ConflictError("该请求标识已用于不同的视频创建参数")
    episode = db.get(Episode, creation.episode_id)
    story = episode.story
    if story.is_deleted or episode.is_deleted:
        raise ConflictError("该请求创建的项目已删除")
    task = db.get(Task, creation.task_id) if creation.task_id is not None else None
    context = ProductionCanvasResolvedContext(
        virtual_ip_id=request.virtual_ip_id,
        environment_id=request.environment_id,
        story_id=story.id,
        episode_id=episode.id,
        task_id=creation.task_id,
    )
    return SingleVideoProjectResponse(
        story_id=story.id,
        story_business_id=story.business_id,
        episode_id=episode.id,
        episode_business_id=episode.business_id,
        task_id=creation.task_id,
        task_status=task.status.value if task else None,
        context=context,
    )


def _resolve_project_spec(
    request: SingleVideoProjectRequest,
) -> ResolvedSingleVideoSpec:
    duration_seconds = (
        request.duration_seconds
        or (request.duration_minutes * 60 if request.duration_minutes else None)
        or 180
    )
    aspect_ratio = request.aspect_ratio or "9:16"
    return ResolvedSingleVideoSpec(
        duration_seconds=int(duration_seconds),
        duration_minutes=max(1, math.ceil(duration_seconds / 60)),
        aspect_ratio=aspect_ratio,
    )
