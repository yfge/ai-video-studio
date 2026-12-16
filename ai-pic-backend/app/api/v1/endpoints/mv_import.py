"""Authenticated local MV import and owner-only playback."""

from __future__ import annotations

from app.core.database import get_db
from app.core.middleware import get_current_active_user
from app.models.user import User
from app.schemas.timeline import TimelineResponse
from app.services.mv_assets import PREFIX, owned_file
from app.services.mv_import import import_mv
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/episodes/{episode_id}/timelines/import-mv",
    response_model=TimelineResponse,
    summary="Import local shots, music and optional UTF-8 SRT as a new cut",
)
def import_episode_mv(
    episode_id: int,
    script_id: int = Form(..., gt=0),
    title: str = Form("MV", min_length=1, max_length=255),
    clips: list[UploadFile] = File(...),
    music: UploadFile | None = File(None),
    captions: UploadFile | None = File(None),
    manifest: str = Form("{}", max_length=262144),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> TimelineResponse:
    return import_mv(
        db,
        episode_id=episode_id,
        script_id=script_id,
        user_id=current_user.id,
        title=title,
        clips=clips,
        music=music,
        captions=captions,
        manifest=manifest,
    )


@router.get("/mv-assets/{folder}/{filename}", response_class=FileResponse)
def read_mv_asset(
    folder: str,
    filename: str,
    poster: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> FileResponse:
    path, media_type = owned_file(
        db, f"{PREFIX}{folder}/{filename}", current_user.id, poster=poster
    )
    return FileResponse(
        path,
        media_type=media_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
