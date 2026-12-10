
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.research_conversation import ResearchConversation
from app.models.research_conversation_message import (
    ResearchConversationMessage,
)
from app.repositories.research_conversation_repository import (
    ResearchConversationRepository,
)


class ResearchConversationService:
    DEFAULT_CONVERSATION_LIMIT = 20
    MAX_CONVERSATION_LIMIT = 100

    DEFAULT_MESSAGE_LIMIT = 50
    MAX_MESSAGE_LIMIT = 200

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = ResearchConversationRepository(db)

    @staticmethod
    def _validate_pagination(
        *,
        offset: int,
        limit: int,
        maximum_limit: int,
    ) -> None:
        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        if limit < 1 or limit > maximum_limit:
            raise ValueError(
                f"Limit must be between 1 and {maximum_limit}."
            )

    @staticmethod
    def _normalize_title(title: str | None) -> str | None:
        if title is None:
            return None

        normalized = title.strip()

        if not normalized:
            return None

        if len(normalized) > 300:
            raise ValueError("Conversation title cannot exceed 300 characters.")

        return normalized

    @staticmethod
    def _normalize_content(
        content: str,
        *,
        field_name: str,
        maximum_length: int,
    ) -> str:
        normalized = content.strip()

        if not normalized:
            raise ValueError(f"{field_name} cannot be empty.")

        if len(normalized) > maximum_length:
            raise ValueError(
                f"{field_name} cannot exceed {maximum_length} characters."
            )

        return normalized

    def create_conversation(
        self,
        *,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
        title: str | None = None,
    ) -> ResearchConversation:
        normalized_title = self._normalize_title(title)

        return self.repository.create_conversation(
            project_id=project_id,
            task_id=task_id,
            user_id=user_id,
            title=normalized_title,
        )

    def list_conversations(
        self,
        *,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = DEFAULT_CONVERSATION_LIMIT,
    ) -> tuple[list[ResearchConversation], int]:
        self._validate_pagination(
            offset=offset,
            limit=limit,
            maximum_limit=self.MAX_CONVERSATION_LIMIT,
        )

        return self.repository.list_conversations(
            project_id=project_id,
            task_id=task_id,
            user_id=user_id,
            offset=offset,
            limit=limit,
        )

    def get_conversation(
        self,
        *,
        conversation_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        task_id: uuid.UUID | None = None,
    ) -> ResearchConversation:
        conversation = self.repository.get_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=user_id,
            task_id=task_id,
        )

        if conversation is None:
            raise LookupError("Conversation not found.")

        return conversation

    def get_conversation_detail(
        self,
        *,
        conversation_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = DEFAULT_MESSAGE_LIMIT,
    ) -> tuple[
        ResearchConversation,
        list[ResearchConversationMessage],
        int,
    ]:
        self._validate_pagination(
            offset=offset,
            limit=limit,
            maximum_limit=self.MAX_MESSAGE_LIMIT,
        )

        conversation = self.get_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=user_id,
        )

        messages, total = self.repository.list_messages(
            conversation_id=conversation.id,
            offset=offset,
            limit=limit,
        )

        return conversation, messages, total

    def save_message_pair(
        self,
        *,
        conversation_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        question: str,
        answer: str,
        citations: list[dict[str, Any]] | None = None,
        assistant_metadata: dict[str, Any] | None = None,
    ) -> tuple[
        ResearchConversationMessage,
        ResearchConversationMessage,
    ]:
        conversation = self.get_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=user_id,
        )

        if conversation.status != "active":
            raise ValueError("Archived conversations cannot receive messages.")

        normalized_question = self._normalize_content(
            question,
            field_name="Question",
            maximum_length=2000,
        )

        normalized_answer = self._normalize_content(
            answer,
            field_name="Answer",
            maximum_length=30000,
        )

        return self.repository.create_message_pair(
            conversation_id=conversation.id,
            user_content=normalized_question,
            assistant_content=normalized_answer,
            citations=citations,
            assistant_metadata=assistant_metadata,
        )

    def update_conversation(
        self,
        *,
        conversation_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        title: str | None = None,
        status: str | None = None,
    ) -> ResearchConversation:
        if status is not None and status not in {"active", "archived"}:
            raise ValueError("Status must be 'active' or 'archived'.")

        normalized_title = self._normalize_title(title)

        conversation = self.get_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=user_id,
        )

        return self.repository.update_conversation(
            conversation,
            title=normalized_title,
            status=status,
        )

    def delete_conversation(
        self,
        *,
        conversation_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        conversation = self.get_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=user_id,
        )

        self.repository.delete_conversation(conversation)
