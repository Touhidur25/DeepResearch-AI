
import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ResearchConversationMessage(Base):
    __tablename__ = "research_conversation_messages"

    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'assistant')",
            name="ck_research_conversation_messages_role",
        ),
        CheckConstraint(
            "message_index >= 0",
            name="ck_research_conversation_messages_index",
        ),
        Index(
            "ix_research_conversation_messages_conversation_created",
            "conversation_id",
            "created_at",
        ),
        Index(
            "ix_research_conversation_messages_conversation_index",
            "conversation_id",
            "message_index",
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "research_conversations.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    message_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    role: Mapped[Literal["user", "assistant"]] = mapped_column(
        String(20),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    citations: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    message_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
