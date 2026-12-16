"""Send the finished edit to the normal render queue and reconcile both statuses."""

from app.models.task import TaskStatus
from app.repositories.mv_task_repository import MVTaskRepository
from app.repositories.timeline_repository import TimelineRepository
from app.schemas.timeline import RenderJobCreate
from app.services.mv_production import KIND, params
from app.services.timeline_service import TimelineService


def complete(db, job):
    if job is None or job.status not in ("failed", "cancelled", "succeeded"):
        return
    timeline = TimelineRepository(db).get_by_id(job.timeline_id)
    if not timeline or not isinstance(timeline.spec, dict):
        return
    source = timeline.spec.get("source")
    if not isinstance(source, dict) or not isinstance(source.get("mv_task_id"), int):
        return
    task = MVTaskRepository(db).lock_processing(source["mv_task_id"], job.created_by)
    if not task:
        return
    state = params(task)
    if (
        state.get("kind") != KIND
        or state.get("timeline_id") != job.timeline_id
        or state.get("render_job_id") != job.id
    ):
        return
    ok = job.status == "succeeded"
    task.status = TaskStatus.COMPLETED if ok else TaskStatus.FAILED
    if not ok:
        task.error_message = "成片渲染失败，请检查渲染记录后继续。"
    else:
        task.result_file_path = (job.log or {}).get("output_url")
    db.commit()


def export(production, user):
    db = production.db
    s = production.s
    production.save("提交成片渲染")
    payload = RenderJobCreate(
        timeline_version=1,
        render_type="final",
        preset={"fps": 24, "resolution": "1280x720", "audio_mode": "required"},
    )
    service = TimelineService(db)
    result = service.queue_render_job(s["timeline_id"], payload, user)
    if result.status in ("failed", "cancelled") and result.id == s.get("render_job_id"):
        result = service.queue_render_job(
            s["timeline_id"],
            payload.model_copy(update={"force_new_attempt": True}),
            user,
        )
    s["render_job_id"] = result.id
    production.save("正在导出成片")
    # Eager workers, and short jobs, can finish before the checkpoint above.
    complete(db, MVTaskRepository(db).render_job(result.id))
