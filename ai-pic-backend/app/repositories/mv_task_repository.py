"""Row locks and conditional writes for Studio MV jobs. The caller owns commits."""

from __future__ import annotations

from app.models.script import Episode, Script, Story
from app.models.task import Task, TaskStatus, TaskType
from app.models.timeline import RenderJob
from app.repositories.task_repository import TaskRepository
from sqlalchemy.orm import Query


class MVTaskRepository(TaskRepository):
    def lock_script(
        self, user_id: int, episode_id: int, script_id: int
    ) -> Script | None:
        # Both start and resume lock the script before locking any task rows.
        return (
            self.session.query(Script)
            .join(Episode, Script.episode_id == Episode.id)
            .join(Story, Episode.story_id == Story.id)
            .filter(
                Script.id == script_id,
                Script.episode_id == episode_id,
                Story.user_id == user_id,
                Script.is_deleted.is_(False),
                Episode.is_deleted.is_(False),
                Story.is_deleted.is_(False),
            )
            .populate_existing()
            .with_for_update()
            .first()
        )

    def _tasks(self, user_id: int) -> Query:
        return self.session.query(Task).filter(
            Task.user_id == user_id,
            Task.task_type == TaskType.TIMELINE_PIPELINE,
            Task.is_deleted.is_(False),
        )

    def for_script(
        self, user_id: int, business_id: str, *, lock: bool = False
    ) -> list[Task]:
        query = (
            self._tasks(user_id)
            .filter(Task.target_business_id == business_id)
            .order_by(Task.id.desc())
        )
        # A regular SELECT may still see the snapshot from authentication under
        # MySQL REPEATABLE READ, even after waiting for the script lock.
        if lock:
            query = query.populate_existing().with_for_update()
        return query.all()

    def lock_processing(self, task_id: int, user_id: int) -> Task | None:
        return (
            self._tasks(user_id)
            .filter(Task.id == task_id, Task.status == TaskStatus.PROCESSING)
            .populate_existing()
            .with_for_update()
            .first()
        )

    def claim(self, task_id: int, user_id: int) -> bool:
        return (
            self._tasks(user_id)
            .filter(Task.id == task_id, Task.status == TaskStatus.PENDING)
            .update({Task.status: TaskStatus.PROCESSING}, synchronize_session=False)
            == 1
        )

    def checkpoint(self, task_id: int, user_id: int, parameters: str) -> bool:
        return (
            self._tasks(user_id)
            .filter(Task.id == task_id, Task.status == TaskStatus.PROCESSING)
            .update({Task.parameters: parameters}, synchronize_session=False)
            == 1
        )

    def fail_if_status(
        self, task_id: int, user_id: int, expected: TaskStatus, message: str
    ) -> None:
        self._tasks(user_id).filter(Task.id == task_id, Task.status == expected).update(
            {Task.status: TaskStatus.FAILED, Task.error_message: message},
            synchronize_session=False,
        )

    def render_job(self, job_id: int) -> RenderJob | None:
        return self.session.get(RenderJob, job_id, populate_existing=True)
