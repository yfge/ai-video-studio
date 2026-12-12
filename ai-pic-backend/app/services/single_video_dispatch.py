"""Deliver committed single-video tasks, including work accepted during a broker outage."""

import logging

from app.core.database import SessionLocal
from app.repositories.single_video_creation_repository import (
    SingleVideoCreationRepository,
)
from app.services.task_worker_single_video import generate_single_video_script
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def deliver_single_video_task(db: Session, task_id: int) -> None:
    if not SingleVideoCreationRepository(db).reserve_delivery(task_id):
        return
    generate_single_video_script.delay(task_id)


def try_deliver_single_video(task_id: int) -> None:
    # The HTTP response has already been sent. Beat can recover an expired
    # reservation if publishing fails or the API process exits.
    with SessionLocal() as db:
        try:
            deliver_single_video_task(db, task_id)
        except Exception:
            logger.exception("Could not deliver single-video task %s", task_id)


def dispatch_due_single_videos() -> None:
    with SessionLocal() as db:
        task_ids = SingleVideoCreationRepository(db).due_task_ids(50)
    for task_id in task_ids:
        try_deliver_single_video(task_id)
