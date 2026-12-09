
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FollowUpResearch(Base):
    __tablename__ = "follow_up_researches"

    __table_args__ = (
        UniqueConstraint(
            "follow_up_task_id",
            name="uq_follow_up_researches_follow_up_task_id",
        ),
        CheckConstraint(
            "original_task_id != follow_up_task_id",
            name="ck_follow_up_researches_different_tasks",
        ),
        Index(
            "ix_follow_up_researches_project_id",
            "project_id",
        ),
        Index(
            "ix_follow_up_researches_original_task_id",
            "original_task_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "research_projects.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    original_task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "research_tasks.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    follow_up_task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "research_tasks.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    question: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<FollowUpResearch("
            f"id={self.id}, "
            f"original_task_id={self.original_task_id}, "
            f"follow_up_task_id={self.follow_up_task_id}"
            f")>"
        )
