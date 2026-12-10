
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ResearchTask(Base):
    __tablename__ = "research_tasks"

    __table_args__ = (
        CheckConstraint(
            "depth IN ('beginner', 'intermediate', 'advanced', 'expert')",
            name="ck_research_tasks_depth",
        ),
        CheckConstraint(
            "mode IN ('quick', 'deep')",
            name="ck_research_tasks_mode",
        ),
        CheckConstraint(
            "output_language IN ('english', 'bangla')",
            name="ck_research_tasks_output_language",
        ),
        CheckConstraint(
            "status IN ('pending', 'queued', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_research_tasks_status",
        ),
        CheckConstraint(
            "max_sources BETWEEN 1 AND 100",
            name="ck_research_tasks_max_sources",
        ),
        CheckConstraint(
            "progress BETWEEN 0 AND 100",
            name="ck_research_tasks_progress",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    topic: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    depth: Mapped[str] = mapped_column(
        String(20),
        default="intermediate",
        server_default="intermediate",
        nullable=False,
    )

    mode: Mapped[str] = mapped_column(
        String(20),
        default="deep",
        server_default="deep",
        nullable=False,
    )

    output_language: Mapped[str] = mapped_column(
        String(20),
        default="english",
        server_default="english",
        nullable=False,
    )

    max_sources: Mapped[int] = mapped_column(
        Integer,
        default=20,
        server_default="20",
        nullable=False,
    )

    additional_instructions: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    custom_urls: Mapped[list[str]] = mapped_column(
        JSONB,
        default=list,
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        nullable=False,
        index=True,
    )

    progress: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<ResearchTask("
            f"id={self.id}, "
            f"topic={self.topic}, "
            f"project_id={self.project_id}, "
            f"status={self.status}, "
            f"progress={self.progress})>"
        )
