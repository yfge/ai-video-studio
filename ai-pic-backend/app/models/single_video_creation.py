from app.core.database import Base
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String


class SingleVideoCreation(Base):
    """A client's creation request and its durable delivery to the script worker."""

    __tablename__ = "single_video_creations"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    request_key = Column(String(32), primary_key=True)
    request_hash = Column(String(64), nullable=False)
    episode_id = Column(
        Integer, ForeignKey("episodes.id", ondelete="CASCADE"), nullable=False
    )
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="SET NULL"), unique=True)
    dispatch_after = Column(DateTime, index=True)
