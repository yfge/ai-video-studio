from datetime import datetime, timedelta

from app.models.single_video_creation import SingleVideoCreation
from app.models.task import Task, TaskStatus
from sqlalchemy import select, update
from sqlalchemy.orm import Session


class SingleVideoCreationRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, user_id: int, request_key: str) -> SingleVideoCreation | None:
        return self.db.get(SingleVideoCreation, (user_id, request_key))

    def due_task_ids(self, limit: int) -> list[int]:
        return list(
            self.db.scalars(
                select(SingleVideoCreation.task_id)
                .where(
                    SingleVideoCreation.task_id.is_not(None),
                    SingleVideoCreation.dispatch_after <= datetime.utcnow(),
                )
                .order_by(
                    SingleVideoCreation.dispatch_after, SingleVideoCreation.task_id
                )
                .limit(limit)
            )
        )

    def reserve_delivery(self, task_id: int) -> bool:
        now = datetime.utcnow()
        result = self.db.execute(
            update(SingleVideoCreation)
            .where(
                SingleVideoCreation.task_id == task_id,
                SingleVideoCreation.dispatch_after <= now,
            )
            .values(dispatch_after=now + timedelta(seconds=60))
        )
        self.db.commit()
        return result.rowcount == 1

    def fail_eager_delivery(self, task_id: int, user_id: int) -> None:
        self._claim(
            task_id, user_id, status=TaskStatus.FAILED, error_message="剧本任务投递失败"
        )

    def claim_for_worker(self, task_id: int, user_id: int) -> bool:
        return self._claim(task_id, user_id, status=TaskStatus.PROCESSING)

    def _claim(self, task_id: int, user_id: int, **values) -> bool:
        # Clear the delivery marker and claim the pending task in one transaction.
        marker = self.db.execute(
            update(SingleVideoCreation)
            .where(
                SingleVideoCreation.task_id == task_id,
                SingleVideoCreation.user_id == user_id,
                SingleVideoCreation.dispatch_after.is_not(None),
            )
            .values(dispatch_after=None)
        )
        claimed = False
        if marker.rowcount:
            task = self.db.execute(
                update(Task)
                .where(
                    Task.id == task_id,
                    Task.user_id == user_id,
                    Task.status == TaskStatus.PENDING,
                    Task.is_deleted.is_(False),
                )
                .values(**values)
            )
            claimed = task.rowcount == 1
        self.db.commit()
        return claimed
