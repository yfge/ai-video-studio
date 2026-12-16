"""Create and recover a creator-owned MV through Studio's Task queue."""

import json
from datetime import datetime, timedelta, timezone

from app.models.task import TaskStatus, TaskType
from app.repositories.mv_task_repository import MVTaskRepository
from app.repositories.script_repository import ScriptRepository
from app.services.mv_direction_plan import DirectionError, parse_plan
from app.services.task_dispatch import dispatch_celery_task
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

KIND = "mv_production"


class MVBrief(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    lyrics: str = Field(min_length=1, max_length=2800)
    brief: str = Field(min_length=1, max_length=900)
    music_prompt: str = Field(min_length=1, max_length=900)
    direction: dict | None = None

    @field_validator("direction")
    @classmethod
    def check_direction(cls, value):
        if value is None:
            return value
        shots = value.get("shots")
        if not isinstance(shots, list) or not 4 <= len(shots) <= 40 or len(shots) % 4:
            raise ValueError("每页四镜，最多十页")
        try:
            parse_plan(json.dumps(value, ensure_ascii=False), len(shots))
        except DirectionError as exc:
            raise ValueError(str(exc)) from None
        return value


class MVRequest(MVBrief):
    script_id: int = Field(gt=0)


def owned_script(db, user_id, episode_id, script_id):
    script = ScriptRepository(db).get_with_relations(
        script_id=script_id, user_id=user_id
    )
    if not script or script.episode_id != episode_id:
        raise HTTPException(404, "未找到可用的剧集和剧本")
    return script


def params(task):
    try:
        state = json.loads(task.parameters or "{}")
    except ValueError:
        return {}
    return state if isinstance(state, dict) else {}


def _latest(tasks):
    return next((t for t in tasks if params(t).get("kind") == KIND), None)


def latest(db, user_id, script):
    return _latest(MVTaskRepository(db).for_script(user_id, script.business_id))


def _lock_script_tasks(repo, user_id, episode_id, script_id):
    script = repo.lock_script(user_id, episode_id, script_id)
    if not script:
        raise HTTPException(404, "未找到可用的剧集和剧本")
    return script, repo.for_script(user_id, script.business_id, lock=True)


def view(db, task):
    state = params(task)
    status = task.status
    step = "成片已导出" if status == TaskStatus.COMPLETED else state["step"]
    error = task.error_message
    if status == TaskStatus.PROCESSING and state.get("render_job_id"):
        job = MVTaskRepository(db).render_job(state["render_job_id"])
        if not job or job.is_deleted or job.status in ("failed", "cancelled"):
            status = TaskStatus.FAILED
            error = "成片导出失败，请在渲染记录中检查后重试。"
        elif job.status == "succeeded":
            status = TaskStatus.COMPLETED
            step = "成片已导出"
    images = state.get("art", [])
    plan = state.get("direction") or state.get("plan")
    if plan and not state.get("direction"):
        # The numeric image bindings belong to H3, not to the reading copy.
        shots = [
            {**shot, "prompt": shot["prompt"].partition("。")[2]}
            for shot in plan["shots"]
        ]
        plan = {**plan, "shots": shots}
    return dict(
        task_id=task.id,
        status=status,
        step=step,
        error=error,
        completed_shots=len(state.get("videos", [])),
        plan=plan,
        total_shots=len(state.get("durations", []))
        or (len(plan["shots"]) if plan else 0),
        timeline_id=state.get("timeline_id"),
        render_job_id=state.get("render_job_id"),
        reference_url=images[0]["url"] if images else None,
        assets=[{k: a[k] for k in ("kind", "name", "url")} for a in images],
    )


def dispatch(db, task):
    uid = task.user_id
    db.commit()
    tid = task.id
    try:
        if not dispatch_celery_task(task, uid):
            raise RuntimeError
    except Exception:
        db.rollback()
        MVTaskRepository(db).fail_if_status(
            tid, uid, TaskStatus.PENDING, "任务队列暂不可用，请检查工作进程。"
        )
        db.commit()
    db.expire_all()
    return view(db, task)


def start(db, user_id, episode_id, draft):
    repo = MVTaskRepository(db)
    script, tasks = _lock_script_tasks(repo, user_id, episode_id, draft.script_id)
    previous = _latest(tasks)
    if previous:
        old = params(previous)
        if all(old.get(k) == v for k, v in draft.model_dump().items()):
            return view(db, previous)
        if previous.status in (TaskStatus.PROCESSING, TaskStatus.PENDING):
            raise HTTPException(409, "该剧本已有进行中的 MV 任务")
    state = dict(
        **draft.model_dump(), kind=KIND, episode_id=episode_id, step="等待工作进程"
    )
    if draft.direction:
        state["plan"] = parse_plan(
            json.dumps(draft.direction, ensure_ascii=False),
            len(draft.direction["shots"]),
        )
    task = repo.create(
        user_id=user_id,
        target_business_id=script.business_id,
        title="MV · " + draft.title,
        task_type=TaskType.TIMELINE_PIPELINE,
        status=TaskStatus.PENDING,
        parameters=json.dumps(state, ensure_ascii=False),
    )
    return dispatch(db, task)


def resume(db, user_id, episode_id, task_id):
    repo = MVTaskRepository(db)
    candidate = repo.get_user_task(task_id=task_id, user_id=user_id)
    initial = params(candidate) if candidate else {}
    if initial.get("kind") != KIND or initial.get("episode_id") != episode_id:
        raise HTTPException(404, "未找到该任务")
    script, tasks = _lock_script_tasks(repo, user_id, episode_id, initial["script_id"])
    task = next((t for t in tasks if t.id == task_id), None)
    if task is None:
        raise HTTPException(404, "剧本不匹配")
    state = params(task)
    if (
        state.get("kind") != KIND
        or state.get("episode_id") != episode_id
        or state.get("script_id") != script.id
    ):
        raise HTTPException(404, "未找到该任务")
    if task.status == TaskStatus.COMPLETED:
        return view(db, task)
    if state.get("unconfirmed"):
        raise HTTPException(
            409, "上一次生成请求的结果未知。请先在服务商处确认，避免重复扣费。"
        )
    if task.status in (TaskStatus.PROCESSING, TaskStatus.PENDING):
        stamp = task.updated_at or task.created_at
        if stamp.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc) - timedelta(
            hours=4
        ):
            return view(db, task)
    if _latest(tasks).id != task.id:
        raise HTTPException(409, "请在最新任务上继续")
    task.status = TaskStatus.PENDING
    task.error_message = None
    return dispatch(db, task)
