from app.core.exceptions import ValidationError
from app.models.script import Episode, Story, StoryCharacter
from app.models.user import User
from app.repositories.environment_repository import EnvironmentRepository
from app.repositories.virtual_ip_environment_repository import (
    VirtualIPEnvironmentRepository,
)
from app.repositories.virtual_ip_repository import VirtualIPRepository
from app.schemas.single_video_project import SingleVideoProjectRequest
from sqlalchemy.orm import Session


def _resolve_assets(db: Session, user: User, request: SingleVideoProjectRequest):
    virtual_ip = (
        VirtualIPRepository(db).get_owned_by_id(request.virtual_ip_id, user)
        if request.virtual_ip_id
        else None
    )
    environment = (
        EnvironmentRepository(db).get_owned_by_identifier(
            request.environment_id,
            user,
        )
        if request.environment_id
        else None
    )
    if virtual_ip and environment:
        linked = VirtualIPEnvironmentRepository(db).get_pair(
            virtual_ip_id=int(virtual_ip.id),
            environment_id=int(environment.id),
        )
        if linked is None:
            raise ValidationError(
                "environment_id 不属于指定 virtual_ip_id 的环境资源池",
                field="environment_id",
            )

    return virtual_ip, environment


def create_single_video_hierarchy(
    db: Session,
    user: User,
    request: SingleVideoProjectRequest,
    duration_minutes: int,
    aspect_ratio: str,
) -> tuple[Story, Episode]:
    virtual_ip, environment = _resolve_assets(db, user, request)
    main_characters = (
        [
            {
                "name": virtual_ip.name,
                "role": "protagonist",
                "virtual_ip_id": int(virtual_ip.id),
            }
        ]
        if virtual_ip
        else None
    )
    story = Story(
        user_id=user.id,
        workflow_mode="direct",
        title=request.title,
        story_format="short_drama",
        genre="single_video",
        theme=request.style,
        duration_minutes=duration_minutes,
        default_aspect_ratio=aspect_ratio,
        premise=request.prompt,
        synopsis=request.prompt,
        main_characters=main_characters,
        setting_location=environment.name if environment else None,
        generation_prompt=request.prompt,
        generation_params={"source": "single_video_project"},
        tags=["single-video"],
    )

    db.add(story)
    db.flush()
    episode = Episode(
        story_id=story.id,
        story_business_id=story.business_id,
        episode_number=1,
        title=request.title,
        summary=request.prompt,
        duration_minutes=duration_minutes,
        aspect_ratio=aspect_ratio,
        generation_prompt=request.prompt,
        generation_params={"source": "single_video_project"},
        tags=["single-video"],
    )
    db.add(episode)
    db.flush()

    if virtual_ip:
        db.add(
            StoryCharacter(
                story_id=story.id,
                story_business_id=story.business_id,
                virtual_ip_id=virtual_ip.id,
                virtual_ip_business_id=virtual_ip.business_id,
                character_name=virtual_ip.name,
                role_type="protagonist",
                importance=5,
                background=virtual_ip.description,
            )
        )

    return story, episode
