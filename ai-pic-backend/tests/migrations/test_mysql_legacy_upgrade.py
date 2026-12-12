"""Run against an empty disposable MySQL schema supplied by the caller."""

import os

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory


def test_mysql_upgrade_with_legacy_script_versions():
    url = os.environ.get("MYSQL_MIGRATION_TEST_URL")
    if not url:
        pytest.skip("MYSQL_MIGRATION_TEST_URL requires an empty MySQL test schema")
    engine = sa.create_engine(url)
    assert engine.dialect.name == "mysql"
    assert not sa.inspect(engine).get_table_names(), "Use an empty test schema"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(cfg, "7f3d2a1b9c00")
    metadata = sa.MetaData()
    stories, episodes, scripts = [
        sa.Table(name, metadata, autoload_with=engine)
        for name in ("stories", "episodes", "scripts")
    ]
    with engine.begin() as conn:
        conn.execute(stories.insert().values(id=1, title="短剧", genre="剧情"))
        for number in (1, 2):
            conn.execute(
                episodes.insert().values(
                    id=number,
                    story_id=1,
                    episode_number=number,
                    title=f"第{number}集",
                    plot_points=[{"title": "开场", "order": 1}],
                )
            )
        for script_id, episode_id in ((1, 1), (2, 1), (3, 2)):
            conn.execute(
                scripts.insert().values(
                    id=script_id,
                    episode_id=episode_id,
                    title="开场",
                    storyboard_version=1,
                    scenes=[{"scene_number": 1, "location": "海边"}],
                )
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        assert (
            conn.scalar(sa.text("select version_num from alembic_version"))
            == ScriptDirectory.from_config(cfg).get_current_head()
        )
        assert conn.scalar(sa.text("select count(*) from story_treatments")) == 1
        assert conn.scalar(sa.text("select count(*) from story_step_outlines")) == 2
        pairs = conn.execute(
            sa.text(
                "select s.script_id, o.episode_id from scenes s join story_step_outlines o "
                "on s.story_step_outline_id=o.id order by s.script_id"
            )
        ).all()
        assert pairs == [(1, 1), (2, 1), (3, 2)]
        column = next(
            c
            for c in sa.inspect(conn).get_columns("video_generation_tasks")
            if c["name"] == "provider_task_id"
        )
        assert column["type"].length == 512
    engine.dispose()
