import json

from app.core.celery_app import celery_app
from app.core.database import SessionLocal
from app.models.task import Task
from app.repositories.single_video_creation_repository import (
    SingleVideoCreationRepository,
)


@celery_app.task(name="tasks.dispatch_single_videos")
def dispatch_single_videos_task() -> None:
    from app.services.single_video_dispatch import dispatch_due_single_videos

    dispatch_due_single_videos()


@celery_app.task(name="tasks.single_video_script_generate")
def generate_single_video_script(task_id: int) -> None:
    from app.services.task_worker import script_generate_task

    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if task is None or not SingleVideoCreationRepository(db).claim_for_worker(
            task_id, task.user_id
        ):
            return
        params, user_id = json.loads(task.parameters), task.user_id
    script_generate_task.run(task_id, params, user_id)
