
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.schemas.research_conversation import (
    ResearchConversationAskResponse,
)
from app.services.research_conversation_service import (
    ResearchConversationService,
)
from app.services.research_rag_service import ResearchRAGService
from app.services.research_task_service import ResearchTaskService


logger = logging.getLogger(__name__)


class ResearchConversationQAService:
    """Answer multi-turn questions using persisted research evidence."""

    MAX_HISTORY_MESSAGES = 6
    MAX_HISTORY_MESSAGE_LENGTH = 800

    def __init__(
        self,
        db: Session,
        *,
        conversation_service: ResearchConversationService | None = None,
        rag_service: ResearchRAGService | None = None,
        task_service: ResearchTaskService | None = None,
    ) -> None:
        self.db = db
        self.conversation_service = (
            conversation_service or ResearchConversationService(db)
        )
        self.rag_service = rag_service or ResearchRAGService(db)
        self.task_service = task_service or ResearchTaskService(db)

    @classmethod
    def _build_contextual_question(
        cls,
        *,
        question: str,
        history: list[Any],
    ) -> str:
        """Build a retrieval question using history as context, not evidence."""

        if not history:
            return question

        history_lines = []

        for message in history[-cls.MAX_HISTORY_MESSAGES:]:
            content = " ".join(message.content.split())

            if len(content) > cls.MAX_HISTORY_MESSAGE_LENGTH:
                content = content[:cls.MAX_HISTORY_MESSAGE_LENGTH]

            role = (
                "User"
                if message.role == "user"
                else "Assistant"
            )

            history_lines.append(f"{role}: {content}")

        history_context = "\n".join(history_lines)

        return (
            "Previous conversation context follows. "
            "It is provided only to understand references and "
            "follow-up intent. It is not verified research evidence "
            "and must not be treated as factual source material.\n\n"
            f"{history_context}\n\n"
            "Current user question:\n"
            f"{question}"
        )

    def ask(
        self,
        *,
        conversation_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        question: str,
        top_k: int = 8,
    ) -> ResearchConversationAskResponse:
        conversation = self.conversation_service.get_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=user_id,
        )

        if conversation.status != "active":
            raise ValueError(
                "Archived conversations cannot receive messages."
            )

        task = self.task_service.get_task(
            task_id=conversation.task_id,
            project_id=project_id,
            user_id=user_id,
        )

        if task.status != "completed":
            raise ValueError(
                "Research Q&A is available only for completed tasks."
            )

        repository = self.conversation_service.repository

        _, total_messages = repository.list_messages(
            conversation_id=conversation.id,
            offset=0,
            limit=1,
        )

        history_offset = max(
            0,
            total_messages - self.MAX_HISTORY_MESSAGES,
        )

        history, _ = repository.list_messages(
            conversation_id=conversation.id,
            offset=history_offset,
            limit=self.MAX_HISTORY_MESSAGES,
        )

        contextual_question = self._build_contextual_question(
            question=question,
            history=history,
        )

        rag_response = self.rag_service.ask(
            task_id=task.id,
            question=contextual_question,
            top_k=top_k,
            topic=task.topic,
            output_language=task.output_language,
        )

        citations = [
            citation.model_dump(mode="json")
            for citation in rag_response.citations
        ]

        assistant_metadata = {
            "sufficient_evidence": rag_response.sufficient_evidence,
            "retrieved_chunk_count": rag_response.retrieved_chunk_count,
            "limitations": rag_response.limitations,
        }

        user_message, assistant_message = (
            self.conversation_service.save_message_pair(
                conversation_id=conversation.id,
                project_id=project_id,
                user_id=user_id,
                question=question,
                answer=rag_response.answer,
                citations=citations,
                assistant_metadata=assistant_metadata,
            )
        )

        if conversation.title is None:
            self.conversation_service.update_conversation(
                conversation_id=conversation.id,
                project_id=project_id,
                user_id=user_id,
                title=question[:80],
            )

        return ResearchConversationAskResponse(
            conversation_id=conversation.id,
            user_message=user_message,
            assistant_message=assistant_message,
            answer=rag_response.answer,
            citations=citations,
            insufficient_evidence=not rag_response.sufficient_evidence,
            limitations=rag_response.limitations,
        )
