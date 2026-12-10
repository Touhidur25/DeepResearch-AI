
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.schemas.research_rag import ResearchRAGCitation, ResearchRAGResponse
from app.services.research_conversation_qa_service import (
    ResearchConversationQAService,
)


@pytest.fixture
def qa_dependencies():
    project_id = uuid4()
    task_id = uuid4()
    user_id = uuid4()
    conversation_id = uuid4()

    conversation = SimpleNamespace(
        id=conversation_id,
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        title=None,
        status="active",
    )

    task = SimpleNamespace(
        id=task_id,
        topic="Climate change research",
        output_language="english",
        status="completed",
    )

    user_message = SimpleNamespace(
        id=uuid4(),
        conversation_id=conversation_id,
        message_index=0,
        role="user",
        content="What is the biggest cause?",
        citations=None,
        message_metadata={},
        created_at=datetime.now(UTC),
    )

    assistant_message = SimpleNamespace(
        id=uuid4(),
        conversation_id=conversation_id,
        message_index=1,
        role="assistant",
        content="The research identifies fossil fuel emissions.",
        citations=[],
        message_metadata={},
        created_at=datetime.now(UTC),
    )

    conversation_service = MagicMock()
    conversation_service.get_conversation.return_value = conversation

    conversation_service.repository.list_messages.return_value = (
        [],
        0,
    )

    conversation_service.save_message_pair.return_value = (
        user_message,
        assistant_message,
    )

    rag_service = MagicMock()
    rag_service.ask.return_value = ResearchRAGResponse(
        task_id=str(task_id),
        question="What is the biggest cause?",
        answer="The research identifies fossil fuel emissions.",
        sufficient_evidence=True,
        citations=[
            ResearchRAGCitation(
                chunk_id="chunk-1",
                source_id="source-1",
                title="Climate research",
                url="https://example.test/research",
                quote="Fossil fuel emissions are the primary driver.",
                similarity=0.91,
            )
        ],
        limitations=[],
        retrieved_chunk_count=3,
    )

    task_service = MagicMock()
    task_service.get_task.return_value = task

    service = ResearchConversationQAService(
        MagicMock(),
        conversation_service=conversation_service,
        rag_service=rag_service,
        task_service=task_service,
    )

    return SimpleNamespace(
        service=service,
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        conversation=conversation,
        task=task,
        conversation_service=conversation_service,
        rag_service=rag_service,
        task_service=task_service,
        user_message=user_message,
        assistant_message=assistant_message,
    )


def test_ask_uses_existing_rag_service(qa_dependencies):
    deps = qa_dependencies

    response = deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="What is the biggest cause?",
    )

    deps.rag_service.ask.assert_called_once()

    call_kwargs = deps.rag_service.ask.call_args.kwargs

    assert call_kwargs["task_id"] == deps.task_id
    assert call_kwargs["topic"] == deps.task.topic
    assert call_kwargs["output_language"] == "english"
    assert call_kwargs["top_k"] == 8

    assert response.answer == (
        "The research identifies fossil fuel emissions."
    )


def test_ask_persists_user_and_assistant_messages(qa_dependencies):
    deps = qa_dependencies

    deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="What is the biggest cause?",
    )

    deps.conversation_service.save_message_pair.assert_called_once()

    saved = (
        deps.conversation_service.save_message_pair.call_args.kwargs
    )

    assert saved["question"] == "What is the biggest cause?"
    assert saved["answer"] == (
        "The research identifies fossil fuel emissions."
    )


def test_ask_preserves_validated_rag_citations(qa_dependencies):
    deps = qa_dependencies

    response = deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="What is the biggest cause?",
    )

    assert len(response.citations) == 1
    assert response.citations[0]["chunk_id"] == "chunk-1"

    saved = (
        deps.conversation_service.save_message_pair.call_args.kwargs
    )

    assert saved["citations"][0]["source_id"] == "source-1"


def test_ask_returns_insufficient_evidence_status(qa_dependencies):
    deps = qa_dependencies

    deps.rag_service.ask.return_value = ResearchRAGResponse(
        task_id=str(deps.task_id),
        question="Unknown question",
        answer="The indexed research does not provide enough evidence.",
        sufficient_evidence=False,
        citations=[],
        limitations=["Insufficient research evidence."],
        retrieved_chunk_count=2,
    )

    response = deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="Unknown question",
    )

    assert response.insufficient_evidence is True
    assert response.citations == []
    assert response.limitations


def test_ask_includes_previous_messages_as_context(qa_dependencies):
    deps = qa_dependencies

    previous_messages = [
        SimpleNamespace(
            role="user",
            content="What are the major causes?",
        ),
        SimpleNamespace(
            role="assistant",
            content="The research discusses fossil fuel emissions.",
        ),
    ]

    deps.conversation_service.repository.list_messages.return_value = (
        previous_messages,
        2,
    )

    deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="Which one has the biggest impact?",
    )

    contextual_question = (
        deps.rag_service.ask.call_args.kwargs["question"]
    )

    assert "What are the major causes?" in contextual_question
    assert "Which one has the biggest impact?" in contextual_question
    assert "not verified research evidence" in contextual_question


def test_ask_uses_only_recent_history(qa_dependencies):
    deps = qa_dependencies

    previous_messages = [
        SimpleNamespace(
            role="user",
            content=f"Previous question {index}",
        )
        for index in range(10)
    ]

    deps.conversation_service.repository.list_messages.return_value = (
        previous_messages[-6:],
        10,
    )

    deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="Current question",
    )

    contextual_question = (
        deps.rag_service.ask.call_args.kwargs["question"]
    )

    assert "Previous question 9" in contextual_question
    assert "Previous question 4" in contextual_question
    assert "Previous question 3" not in contextual_question


def test_archived_conversation_is_rejected(qa_dependencies):
    deps = qa_dependencies
    deps.conversation.status = "archived"

    with pytest.raises(ValueError, match="Archived"):
        deps.service.ask(
            conversation_id=deps.conversation.id,
            project_id=deps.project_id,
            user_id=deps.user_id,
            question="Another question",
        )

    deps.rag_service.ask.assert_not_called()


def test_incomplete_task_is_rejected(qa_dependencies):
    deps = qa_dependencies
    deps.task.status = "running"

    with pytest.raises(ValueError, match="completed tasks"):
        deps.service.ask(
            conversation_id=deps.conversation.id,
            project_id=deps.project_id,
            user_id=deps.user_id,
            question="Another question",
        )

    deps.rag_service.ask.assert_not_called()


def test_first_question_generates_conversation_title(qa_dependencies):
    deps = qa_dependencies

    deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="What is the biggest cause?",
    )

    deps.conversation_service.update_conversation.assert_called_once()

    update_kwargs = (
        deps.conversation_service.update_conversation.call_args.kwargs
    )

    assert update_kwargs["title"] == "What is the biggest cause?"


def test_existing_conversation_title_is_preserved(qa_dependencies):
    deps = qa_dependencies
    deps.conversation.title = "Existing conversation"

    deps.service.ask(
        conversation_id=deps.conversation.id,
        project_id=deps.project_id,
        user_id=deps.user_id,
        question="Another question",
    )

    deps.conversation_service.update_conversation.assert_not_called()


def test_rag_failure_does_not_persist_messages(qa_dependencies):
    deps = qa_dependencies
    deps.rag_service.ask.side_effect = RuntimeError("RAG failure")

    with pytest.raises(RuntimeError, match="RAG failure"):
        deps.service.ask(
            conversation_id=deps.conversation.id,
            project_id=deps.project_id,
            user_id=deps.user_id,
            question="What is the biggest cause?",
        )

    deps.conversation_service.save_message_pair.assert_not_called()
