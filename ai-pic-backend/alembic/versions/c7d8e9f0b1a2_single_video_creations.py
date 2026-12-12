"""Record idempotent single-video creations and pending script deliveries."""

import sqlalchemy as sa
from alembic import op

revision = "c7d8e9f0b1a2"
down_revision = "b6c7d8e9f0a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "single_video_creations",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("request_key", sa.String(32), primary_key=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column(
            "episode_id",
            sa.Integer(),
            sa.ForeignKey("episodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Integer(),
            sa.ForeignKey("tasks.id", ondelete="SET NULL"),
            unique=True,
        ),
        sa.Column("dispatch_after", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_single_video_creations_dispatch_after",
        "single_video_creations",
        ["dispatch_after"],
    )


def downgrade() -> None:
    op.drop_table("single_video_creations")
