
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.research_conversation import ResearchConversation
from app.models.research_conversation_message import (
    ResearchConversationMessage,
)


class ResearchConversationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_conversation(
        self,
        *,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
        title: str | None = None,
    ) -> ResearchConversation:
        conversation = ResearchConversation(
            project_id=project_id,
            task_id=task_id,
            user_id=user_id,
            title=title,
        )

        try:
            self.db.add(conversation)
            self.db.commit()
            self.db.refresh(conversation)
            return conversation
        except Exception:
            self.db.rollback()
            raise

    def get_conversation(
        self,
        *,
        conversation_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        task_id: uuid.UUID | None = None,
        lock: bool = False,
    ) -> ResearchConversation | None:
        statement = select(ResearchConversation).where(
            ResearchConversation.id == conversation_id,
            ResearchConversation.project_id == project_id,
            ResearchConversation.user_id == user_id,
        )

        if task_id is not None:
            statement = statement.where(
                ResearchConversation.task_id == task_id
            )

        if lock:
            statement = statement.with_for_update()

        return self.db.scalar(statement)

    def list_conversations(
        self,
        *,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[ResearchConversation], int]:
        filters = (
            ResearchConversation.project_id == project_id,
            ResearchConversation.task_id == task_id,
            ResearchConversation.user_id == user_id,
        )

        total = self.db.scalar(
            select(func.count(ResearchConversation.id)).where(*filters)
        ) or 0

        statement = (
            select(ResearchConversation)
            .where(*filters)
            .order_by(
                ResearchConversation.updated_at.desc(),
                ResearchConversation.created_at.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        conversations = list(self.db.scalars(statement).all())
        return conversations, total

    def list_messages(
        self,
        *,
        conversation_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[ResearchConversationMessage], int]:
        filters = (
            ResearchConversationMessage.conversation_id == conversation_id,
        )

        total = self.db.scalar(
            select(func.count(ResearchConversationMessage.id)).where(
                *filters
            )
        ) or 0

        statement = (
            select(ResearchConversationMessage)
            .where(*filters)
            .order_by(ResearchConversationMessage.message_index.asc())
            .offset(offset)
            .limit(limit)
        )

        messages = list(self.db.scalars(statement).all())
        return messages, total

    def create_message_pair(
        self,
        *,
        conversation_id: uuid.UUID,
        user_content: str,
        assistant_content: str,
        citations: list[dict[str, Any]] | None = None,
        assistant_metadata: dict[str, Any] | None = None,
    ) -> tuple[
        ResearchConversationMessage,
        ResearchConversationMessage,
    ]:
        try:
            conversation = self.db.scalar(
                select(ResearchConversation)
                .where(ResearchConversation.id == conversation_id)
                .with_for_update()
            )

            if conversation is None:
                raise LookupError("Conversation does not exist.")

            current_max_index = self.db.scalar(
                select(func.max(ResearchConversationMessage.message_index))
                .where(
                    ResearchConversationMessage.conversation_id
                    == conversation_id
                )
            )

            next_index = (
                0 if current_max_index is None else current_max_index + 1
            )

            user_message = ResearchConversationMessage(
                conversation_id=conversation_id,
                message_index=next_index,
                role="user",
                content=user_content,
                citations=None,
                message_metadata={},
            )

            assistant_message = ResearchConversationMessage(
                conversation_id=conversation_id,
                message_index=next_index + 1,
                role="assistant",
                content=assistant_content,
                citations=citations,
                message_metadata=assistant_metadata or {},
            )

            self.db.add_all([user_message, assistant_message])

            conversation.updated_at = func.now()

            self.db.commit()
            self.db.refresh(user_message)
            self.db.refresh(assistant_message)

            return user_message, assistant_message

        except Exception:
            self.db.rollback()
            raise

    def update_conversation(
        self,
        conversation: ResearchConversation,
        *,
        title: str | None = None,
        status: str | None = None,
    ) -> ResearchConversation:
        try:
            if title is not None:
                conversation.title = title

            if status is not None:
                conversation.status = status

            conversation.updated_at = func.now()

            self.db.add(conversation)
            self.db.commit()
            self.db.refresh(conversation)
            return conversation
        except Exception:
            self.db.rollback()
            raise

    def delete_conversation(
        self,
        conversation: ResearchConversation,
    ) -> None:
        try:
            self.db.delete(conversation)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
