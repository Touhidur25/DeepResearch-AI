
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KnowledgeEntity(Base):
    __tablename__ = "knowledge_entities"

    __table_args__ = (
        CheckConstraint(
            "entity_type IN "
            "('person', 'organization', 'concept', 'technology', "
            "'location', 'event', 'product', 'method', 'other')",
            name="ck_knowledge_entities_entity_type",
        ),
        UniqueConstraint(
            "task_id",
            "entity_type",
            "normalized_name",
            name="uq_knowledge_entities_task_type_name",
        ),
        UniqueConstraint(
            "task_id",
            "id",
            name="uq_knowledge_entities_task_id_id",
        ),
        Index(
            "ix_knowledge_entities_task_type",
            "task_id",
            "entity_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    entity_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    canonical_name: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
    )

    normalized_name: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    aliases: Mapped[list] = mapped_column(
        JSONB,
        default=list,
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )

    properties: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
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
            f"<KnowledgeEntity("
            f"id={self.id}, "
            f"canonical_name={self.canonical_name}, "
            f"entity_type={self.entity_type}, "
            f"task_id={self.task_id})>"
        )
