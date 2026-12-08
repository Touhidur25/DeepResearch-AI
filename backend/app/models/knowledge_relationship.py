
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KnowledgeRelationship(Base):
    __tablename__ = "knowledge_relationships"

    __table_args__ = (
        CheckConstraint(
            "source_entity_id <> target_entity_id",
            name="ck_knowledge_relationships_different_entities",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_knowledge_relationships_confidence",
        ),
        UniqueConstraint(
            "task_id",
            "source_entity_id",
            "target_entity_id",
            "relation_type",
            name="uq_knowledge_relationships_task_edge",
        ),
        ForeignKeyConstraint(
            ["task_id", "source_entity_id"],
            ["knowledge_entities.task_id", "knowledge_entities.id"],
            ondelete="CASCADE",
            name="fk_knowledge_relationships_source_entity_task",
        ),
        ForeignKeyConstraint(
            ["task_id", "target_entity_id"],
            ["knowledge_entities.task_id", "knowledge_entities.id"],
            ondelete="CASCADE",
            name="fk_knowledge_relationships_target_entity_task",
        ),
        Index(
            "ix_knowledge_relationships_task_type",
            "task_id",
            "relation_type",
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

    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    target_entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    relation_type: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    confidence: Mapped[Decimal] = mapped_column(
        Numeric(4, 3),
        default=Decimal("0.500"),
        server_default="0.500",
        nullable=False,
    )

    properties: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default="{}",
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
            f"<KnowledgeRelationship("
            f"id={self.id}, "
            f"source_entity_id={self.source_entity_id}, "
            f"target_entity_id={self.target_entity_id}, "
            f"relation_type={self.relation_type})>"
        )
