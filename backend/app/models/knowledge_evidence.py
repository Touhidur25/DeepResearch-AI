
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KnowledgeEvidence(Base):
    __tablename__ = "knowledge_evidence"

    __table_args__ = (
        CheckConstraint(
            "(entity_id IS NOT NULL AND relationship_id IS NULL) "
            "OR "
            "(entity_id IS NULL AND relationship_id IS NOT NULL)",
            name="ck_knowledge_evidence_single_target",
        ),
        Index(
            "ix_knowledge_evidence_source_id",
            "source_id",
        ),
        Index(
            "ix_knowledge_evidence_entity",
            "entity_id",
        ),
        Index(
            "ix_knowledge_evidence_relationship",
            "relationship_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_entities.id", ondelete="CASCADE"),
        nullable=True,
    )

    relationship_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_relationships.id", ondelete="CASCADE"),
        nullable=True,
    )

    source_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    source_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    source_title: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    quote: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<KnowledgeEvidence("
            f"id={self.id}, "
            f"source_id={self.source_id}, "
            f"entity_id={self.entity_id}, "
            f"relationship_id={self.relationship_id})>"
        )
