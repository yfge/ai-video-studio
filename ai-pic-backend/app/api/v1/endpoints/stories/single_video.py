from uuid import UUID

from app.core.celery_app import celery_app
from app.core.database import get_db
from app.core.middleware import get_current_active_user
from app.models.user import User
from app.schemas.single_video_project import (
    SingleVideoProjectRequest,
    SingleVideoProjectResponse,
)
from app.services.single_video_dispatch import try_deliver_single_video
from app.services.single_video_project_service import create_single_video_project
from fastapi import APIRouter, BackgroundTasks, Depends, Header
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/single-video",
    response_model=SingleVideoProjectResponse,
    status_code=201,
)
async def create_single_video(
    request: SingleVideoProjectRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    idempotency_key: UUID | None = Header(None),
):
    project = create_single_video_project(
        db,
        current_user,
        request,
        request_key=idempotency_key.hex if idempotency_key else None,
    )
    if (
        project.task_id
        and project.task_status == "pending"
        and not celery_app.conf.task_always_eager
    ):
        background_tasks.add_task(try_deliver_single_video, project.task_id)
    return project
