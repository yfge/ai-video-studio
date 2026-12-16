"""Private MV artwork with synthetic PNGs and an isolated in-memory database."""

from io import BytesIO
from itertools import product

import pytest
from app.core.config import settings
from app.models import (
    Base,
    Environment,
    Episode,
    MediaAsset,
    Scene,
    Script,
    Story,
    StoryCharacter,
    Task,
    User,
    VirtualIP,
    VirtualIPEnvironment,
    VirtualIPImage,
)
from app.models.task import TaskType
from app.services.mv_assets import owned_file, private_file
from app.services.mv_cast import bind_cast, register_art
from app.services.mv_generated_assets import save_generated
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session


@pytest.fixture
def db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as session:
        user = User(
            id=1, username="creator", email="test@example.org", hashed_password="x"
        )
        story = Story(user_id=1, title="航海", genre="MV")
        episode = Episode(story=story, episode_number=1, title="潮汐")
        script = Script(id=1, episode=episode, title="出海")
        session.add_all([user, script, Script(id=2, episode=episode, title="归航")])
        session.flush()
        session.add(
            Task(
                id=1,
                user_id=1,
                title="MV",
                target_business_id=script.business_id,
                task_type=TaskType.TIMELINE_PIPELINE,
                parameters='{"kind":"mv_production","script_id":1,"episode_id":1}',
            )
        )
        session.commit()
        yield session
    engine.dispose()


def _image(db):
    png = BytesIO()
    Image.new("RGB", (12, 8), "blue").save(png, "PNG")
    return save_generated(db, user_id=1, task_id=1, kind="image", data=png.getvalue())


def _register(db, kind, name, image=None, *, script_id=1, user_id=1):
    return register_art(
        db,
        user_id=user_id,
        task_id=1,
        script_id=script_id,
        kind=kind,
        name=name,
        prompt="雨天",
        asset_id=(image or _image(db)).id,
    )


def _rows(db, model):
    return db.scalars(select(model).order_by(model.id)).all()


def test_private_library_rows_and_safe_retries(db, tmp_path):
    portrait = _image(db)
    view = _image(db)
    portrait.extra_metadata = {**portrait.extra_metadata, "ordinal": 1}
    view.extra_metadata = {**view.extra_metadata, "ordinal": 2}
    for _ in range(2):
        ip_id = _register(db, "character", "水手", portrait)
        env_id = _register(db, "scene", "港口", view)
        db.expire_all()

    (ip,) = _rows(db, VirtualIP)
    (image,) = _rows(db, VirtualIPImage)
    (role,) = _rows(db, StoryCharacter)
    (scene,) = _rows(db, Scene)
    (environment,) = _rows(db, Environment)
    assert ip.id == ip_id == image.virtual_ip_id == role.virtual_ip_id
    assert image.virtual_ip_business_id == ip.business_id == role.virtual_ip_business_id
    assert role.story_business_id == scene.script.episode.story.business_id
    assert role.character_name == ip.name == "水手"
    assert not ip.is_public and not image.is_public and image.is_default
    assert image.file_path == ip.default_avatar_url == portrait.file_url
    assert (
        image.oss_url is None
        and image.generation_params["media_asset_id"] == portrait.id
    )
    path, mime = owned_file(db, image.file_path, 1)
    assert mime == image.mime_type == "image/png"
    assert path.stat().st_size == image.file_size > 0
    assert image.filename == path.name == image.original_filename
    assert not (tmp_path / "uploads").exists()
    assert scene.environment_id == environment.id == env_id
    assert scene.environment_business_id == environment.business_id
    assert scene.script_business_id == db.get(Script, 1).business_id
    assert environment.reference_images == [view.file_url]
    assert environment.extra_metadata["media_asset_id"] == view.id
    assert (
        portrait.extra_metadata["ordinal"] == 1 and view.extra_metadata["ordinal"] == 2
    )
    with pytest.raises(HTTPException):
        owned_file(db, image.file_path, 2)
    with pytest.raises(HTTPException):
        _register(db, "scene", "灯塔", portrait)


def test_links_are_unique_and_rollback_with_assets(db):
    characters = [_register(db, "character", name) for name in ("水手", "船长")]
    scenes = [_register(db, "scene", name) for name in ("码头", "甲板", "灯塔")]
    for _ in range(2):
        bind_cast(
            db, user_id=1, script_id=1, characters=characters * 2, scenes=scenes * 2
        )
        links = _rows(db, VirtualIPEnvironment)
        assert len(links) == 6
        assert [(x.virtual_ip_id, x.environment_id) for x in links] == list(
            product(characters, scenes)
        )
        for link in links:
            assert not link.is_deleted and link.user_id == 1
            assert link.virtual_ip_business_id == link.virtual_ip.business_id
            assert link.environment_business_id == link.environment.business_id
            assert link.usage_type == "scene_pool"
        links[0].soft_delete(user_id=1)
        db.flush()
    db.rollback()
    for model in (
        MediaAsset,
        VirtualIP,
        VirtualIPImage,
        StoryCharacter,
        Scene,
        Environment,
        VirtualIPEnvironment,
    ):
        assert not _rows(db, model)


@pytest.mark.parametrize(
    "kind,model,limit", [("character", VirtualIP, 64), ("scene", Environment, 255)]
)
def test_existing_names_get_versions_without_mutating_original(db, kind, model, limit):
    name = "海" * limit
    original = model(name=name, user_id=1, description="保留")
    db.add(original)
    db.flush()
    for i in (2, 3):
        resource_id = _register(db, kind, name)
        item = db.get(model, resource_id)
        assert item.name.endswith(f" · v{i}") and len(item.name) <= limit
    assert original.name == name and original.description == "保留"


@pytest.mark.parametrize(
    "changes",
    [
        {"asset_type": "video"},
        {"origin": "upload"},
        {"created_by": 2},
        {"extra_metadata": {"mv_task_id": 2}},
        {"extra_metadata": {"mv_task_id": 1, "mv_cast": {}}},
        {"extra_metadata": ["corrupt"]},
        {"is_deleted": True},
        {"file_url": "https://example.org/art.png"},
        {"mime_type": "image/jpeg"},
        {"file_url": "/api/v1/mv-assets/../../art.png"},
        {"file_url": "/static/art.png"},
    ],
)
def test_refuse_foreign_deleted_or_public_artwork(db, changes):
    image = _image(db)
    for field, value in changes.items():
        setattr(image, field, value)
    db.flush()
    with pytest.raises(HTTPException):
        _register(db, "character", "水手", image)
    assert not _rows(db, VirtualIP)


def test_wrong_script_missing_file_and_non_member_are_rejected(db):
    image = _image(db)
    for kwargs in [{"script_id": 2}, {"user_id": 2}, {"user_id": None}]:
        with pytest.raises(HTTPException):
            _register(db, "scene", "港口", image, **kwargs)
    private_file(image.file_url).unlink()
    with pytest.raises(HTTPException):
        _register(db, "scene", "港口", image)

    ip = _register(db, "character", "水手")
    scene = _register(db, "scene", "海湾")
    for script, ids in [(1, [scene, 901]), (2, [scene])]:
        with pytest.raises(HTTPException):
            bind_cast(db, user_id=1, script_id=script, characters=[ip], scenes=ids)
    db.flush()
    assert not _rows(db, VirtualIPEnvironment)


@pytest.mark.parametrize(
    "kind,model", [("character", VirtualIP), ("scene", Environment)]
)
def test_retry_does_not_revive_deleted_library_assets(db, kind, model):
    image = _image(db)
    item_id = _register(db, kind, "夜航", image)
    db.get(model, item_id).soft_delete(user_id=1)
    db.flush()
    with pytest.raises(HTTPException):
        _register(db, kind, "夜航", image)
    (old,) = _rows(db, model)
    assert old.is_deleted
