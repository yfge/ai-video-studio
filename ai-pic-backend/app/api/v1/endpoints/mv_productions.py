"""Native episode workspace actions. Never accept provider credentials from a form."""

from app.core.database import get_db
from app.core.middleware import get_current_active_user
from app.models.user import User
from app.services import mv_production as productions
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

router = APIRouter(prefix="/episodes/{episode_id}/mv-productions")


@router.post("")
def create(
    episode_id: int,
    payload: productions.MVRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_active_user),
):
    return productions.start(db, user.id, episode_id, payload)


@router.get("/latest")
def latest(
    episode_id: int,
    response: Response,
    script_id: int = Query(gt=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_active_user),
):
    response.headers["Cache-Control"] = "private, no-store"
    script = productions.owned_script(db, user.id, episode_id, script_id)
    task = productions.latest(db, user.id, script)
    return productions.view(db, task) if task else {"success": True, "data": None}


@router.post("/{task_id}/resume")
def resume(
    episode_id: int,
    task_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_active_user),
):
    return productions.resume(db, user.id, episode_id, task_id)
