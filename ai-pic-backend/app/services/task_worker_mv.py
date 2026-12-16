"""Celery boundary for creator-initiated, resumable MV production."""

from app.core.celery_app import celery_app
from app.core.database import get_task_db


@celery_app.task(name="tasks.generate_mv", soft_time_limit=13800, time_limit=14400)
def generate_mv_task(task_id: int, user_id: int) -> None:
    from app.services.mv_pipeline import produce

    with get_task_db() as db:
        produce(db, task_id, user_id)
