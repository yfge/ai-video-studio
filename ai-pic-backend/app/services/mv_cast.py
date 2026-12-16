"""Register private MV artwork in the Studio libraries in the worker transaction."""

from __future__ import annotations

from itertools import count

from app.models.script import StoryCharacter
from app.models.story_structure import Scene
from app.repositories.base import BaseRepository
from app.repositories.environment_repository import EnvironmentRepository
from app.repositories.script_repository import ScriptRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.timeline_repository import MediaAssetRepository
from app.repositories.virtual_ip_environment_repository import (
    VirtualIPEnvironmentRepository,
)
from app.repositories.virtual_ip_image_repository import VirtualIPImageRepository
from app.repositories.virtual_ip_repository import VirtualIPRepository
from app.services.mv_assets import private_file
from fastapi import HTTPException
from sqlalchemy.orm import Session


def _owned_script(db, user_id, script_id):
    if user_id is None:
        raise HTTPException(404, "MV script not found")
    script = ScriptRepository(db).get_with_relations(
        script_id=script_id, user_id=user_id
    )
    if not script:
        raise HTTPException(404, "MV script not found")
    return script


def _artwork(db, script, task_id, asset_id):
    user_id = script.episode.story.user_id
    task = TaskRepository(db).get_user_task(task_id=task_id, user_id=user_id)
    if not task or task.target_business_id != script.business_id:
        raise HTTPException(404, "MV task not found")
    asset = MediaAssetRepository(db).get_by(
        id=asset_id,
        created_by=user_id,
        asset_type="image",
        origin="generated",
        mime_type="image/png",
        is_deleted=False,
    )
    if not asset:
        raise HTTPException(404, "MV artwork not found")
    # Serialize duplicate deliveries of the same image before reading its link.
    db.refresh(asset, attribute_names=["extra_metadata"], with_for_update=True)
    metadata = asset.extra_metadata
    if not isinstance(metadata, dict) or metadata.get("mv_task_id") != task_id:
        raise HTTPException(404, "MV artwork not found")
    try:
        path = private_file(asset.file_url or "")
        if path.suffix != ".png" or path.parent.name == "renders":
            raise ValueError
        return asset, path.name, path.stat().st_size
    except (OSError, RuntimeError, ValueError):
        raise HTTPException(404, "Private MV image not found") from None


def _available_name(repo, user_id, name, limit):
    for version in count(1):
        suffix = "" if version == 1 else f" · v{version}"
        candidate = name[: limit - len(suffix)].rstrip() + suffix
        if not repo.exists(user_id=user_id, name=candidate, is_deleted=False):
            return candidate


def _character(db, story, name, prompt, url, source, filename, size):
    repo = VirtualIPRepository(db)
    ip = repo.create(
        user_id=story.user_id,
        name=_available_name(repo, story.user_id, name, 64),
        description=prompt,
        style_prompt=prompt,
        default_avatar_url=url,
        is_public=False,
        tags=["MV"],
    )
    db.flush()
    VirtualIPImageRepository(db).create(
        virtual_ip_id=ip.id,
        virtual_ip_business_id=ip.business_id,
        filename=filename,
        original_filename=filename,
        file_path=url,
        file_size=size,
        mime_type="image/png",
        category="avatar",
        prompt=prompt,
        generation_params=source,
        is_default=True,
        is_public=False,
    )
    BaseRepository(StoryCharacter, db).create(
        story_id=story.id,
        story_business_id=story.business_id,
        virtual_ip_id=ip.id,
        virtual_ip_business_id=ip.business_id,
        character_name=ip.name,
        role_type="protagonist",
        importance=5,
        background=ip.description,
    )
    return ip.id


def _scene(db, script, name, prompt, url, source):
    repo = EnvironmentRepository(db)
    user_id = script.episode.story.user_id
    environment = repo.create(
        user_id=user_id,
        name=_available_name(repo, user_id, name, 255),
        description=prompt,
        reference_images=[url],
        tags=["MV"],
        extra_metadata=source,
    )
    db.flush()
    scenes = BaseRepository(Scene, db)
    existing = scenes.list_by(script_id=script.id, is_deleted=False)
    numbers = [int(s.scene_number) for s in existing if s.scene_number.isdecimal()]
    scenes.create(
        script_id=script.id,
        script_business_id=script.business_id,
        environment_id=environment.id,
        environment_business_id=environment.business_id,
        scene_number=str(max(numbers, default=0) + 1),
        slug_line=environment.name,
        location=environment.name,
        summary=prompt,
        extra_metadata=source,
    )
    return environment.id


def _member(db, script, kind, resource_id):
    owner = script.episode.story.user_id
    if kind == "character":
        repo = VirtualIPRepository(db)
        association = BaseRepository(StoryCharacter, db).get_by(
            story_id=script.episode.story_id,
            virtual_ip_id=resource_id,
            is_deleted=False,
        )
    else:
        repo = EnvironmentRepository(db)
        association = BaseRepository(Scene, db).get_by(
            script_id=script.id, environment_id=resource_id, is_deleted=False
        )
    item = repo.get_by(id=resource_id, user_id=owner, is_deleted=False)
    if not item or not association:
        raise HTTPException(404, "MV cast member not found")
    return item


def register_art(
    db: Session,
    *,
    user_id: int,
    task_id: int,
    script_id: int,
    kind: str,
    name: str,
    prompt: str,
    asset_id: int,
) -> int:
    """Reuse only an exact retry of this asset, never a matching display name."""
    if kind not in ("character", "scene") or not name.strip():
        raise HTTPException(422, "Invalid MV artwork")
    # The worker disables autoflush. Preserve pending changes across the row lock.
    db.flush()
    script = _owned_script(db, user_id, script_id)
    asset, filename, size = _artwork(db, script, task_id, asset_id)
    previous = asset.extra_metadata.get("mv_cast")
    if previous is not None:
        if (
            not isinstance(previous, dict)
            or previous.get("kind") != kind
            or previous.get("script_id") != script_id
            or type(previous.get("id")) is not int
        ):
            raise HTTPException(409, "MV artwork is already registered")
        return _member(db, script, kind, previous["id"]).id

    source = dict(media_asset_id=asset.id, mv_task_id=task_id, script_id=script_id)
    args = (name.strip(), prompt, asset.file_url, source)
    if kind == "character":
        resource_id = _character(db, script.episode.story, *args, filename, size)
    else:
        resource_id = _scene(db, script, *args)
    asset.extra_metadata = {
        **asset.extra_metadata,
        "mv_cast": {"kind": kind, "script_id": script_id, "id": resource_id},
    }
    db.flush()
    return resource_id


def bind_cast(
    db: Session,
    *,
    user_id: int,
    script_id: int,
    characters: list[int],
    scenes: list[int],
) -> None:
    """Add missing scene-pool links after validating the entire selection."""
    script = _owned_script(db, user_id, script_id)
    ips = [_member(db, script, "character", i) for i in dict.fromkeys(characters)]
    environments = [_member(db, script, "scene", i) for i in dict.fromkeys(scenes)]
    repo = VirtualIPEnvironmentRepository(db)
    for ip in ips:
        for index, environment in enumerate(environments):
            pair = dict(virtual_ip_id=ip.id, environment_id=environment.id)
            link = repo.get_pair(**pair, include_deleted=True)
            if link and not link.is_deleted:
                continue
            if link:
                link.is_deleted = False
                link.deleted_at = link.deleted_by = link.deleted_reason = None
            else:
                link = repo.create(**pair, usage_type="scene_pool", sort_order=index)
            link.user_id = user_id
            link.virtual_ip_business_id = ip.business_id
            link.environment_business_id = environment.business_id
    db.flush()
