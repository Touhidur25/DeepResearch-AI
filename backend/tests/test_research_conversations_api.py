import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes import research_conversations as routes
from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.services.research_rag_service import (
    ResearchRAGIndexNotReadyError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
)


@pytest.fixture
def identifiers():
    return {
        "project_id": uuid.uuid4(),
        "task_id": uuid.uuid4(),
        "user_id": uuid.uuid4(),
        "conversation_id": uuid.uuid4(),
        "message_id": uuid.uuid4(),
        "assistant_message_id": uuid.uuid4(),
    }


@pytest.fixture
def api_client(identifiers):
    app = FastAPI()
    app.include_router(routes.router, prefix="/api/v1")

    current_user = MagicMock(spec=User)
    current_user.id = identifiers["user_id"]
    current_user.is_active = True

    app.dependency_overrides[get_current_active_user] = (
        lambda: current_user
    )
    app.dependency_overrides[get_db] = lambda: MagicMock()

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def completed_task(identifiers):
    return SimpleNamespace(
        id=identifiers["task_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        status="completed",
        topic="Artificial Intelligence",
        output_language="English",
    )


def make_conversation(identifiers, **overrides):
    now = datetime.now(timezone.utc)

    values = {
        "id": identifiers["conversation_id"],
        "project_id": identifiers["project_id"],
        "task_id": identifiers["task_id"],
        "user_id": identifiers["user_id"],
        "title": "Research discussion",
        "status": "active",
        "conversation_metadata": {},
        "created_at": now,
        "updated_at": now,
    }
    values.update(overrides)

    return SimpleNamespace(**values)


def make_message(
    identifiers,
    *,
    role="user",
    content="What are the main findings?",
    message_index=0,
    message_id=None,
    citations=None,
    message_metadata=None,
):
    return SimpleNamespace(
        id=message_id or identifiers["message_id"],
        conversation_id=identifiers["conversation_id"],
        message_index=message_index,
        role=role,
        content=content,
        citations=citations,
        message_metadata=message_metadata or {},
        created_at=datetime.now(timezone.utc),
    )


def configure_completed_task(monkeypatch, completed_task):
    task_service = MagicMock()
    task_service.get_task.return_value = completed_task

    monkeypatch.setattr(
        routes,
        "ResearchTaskService",
        lambda db: task_service,
    )

    return task_service


def test_create_conversation_success(
    api_client,
    identifiers,
    completed_task,
    monkeypatch,
):
    task_service = configure_completed_task(
        monkeypatch,
        completed_task,
    )

    conversation = make_conversation(identifiers)
    conversation_service = MagicMock()
    conversation_service.create_conversation.return_value = conversation

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/tasks/{identifiers['task_id']}/conversations"
        ),
        json={"title": "  Research discussion  "},
    )

    assert response.status_code == 201
    body = response.json()

    assert body["id"] == str(identifiers["conversation_id"])
    assert body["project_id"] == str(identifiers["project_id"])
    assert body["task_id"] == str(identifiers["task_id"])
    assert body["title"] == "Research discussion"
    assert body["status"] == "active"
    assert body["messages"] == []

    task_service.get_task.assert_called_once()
    conversation_service.create_conversation.assert_called_once_with(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        title="Research discussion",
    )


def test_create_conversation_rejects_incomplete_task(
    api_client,
    identifiers,
    completed_task,
    monkeypatch,
):
    completed_task.status = "running"
    task_service = configure_completed_task(
        monkeypatch,
        completed_task,
    )

    conversation_service = MagicMock()
    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/tasks/{identifiers['task_id']}/conversations"
        ),
        json={},
    )

    assert response.status_code == 409
    assert "completed research tasks" in response.json()["detail"]
    conversation_service.create_conversation.assert_not_called()
    task_service.get_task.assert_called_once()


@pytest.mark.parametrize(
    ("exception", "expected_status", "expected_detail"),
    [
        (
            ResearchProjectNotFoundError("Project not found"),
            404,
            "Research project not found.",
        ),
        (
            ResearchTaskNotFoundError("Task not found"),
            404,
            "Research task not found.",
        ),
    ],
)
def test_create_conversation_handles_missing_project_or_task(
    api_client,
    identifiers,
    completed_task,
    monkeypatch,
    exception,
    expected_status,
    expected_detail,
):
    task_service = MagicMock()
    task_service.get_task.side_effect = exception

    monkeypatch.setattr(
        routes,
        "ResearchTaskService",
        lambda db: task_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/tasks/{identifiers['task_id']}/conversations"
        ),
        json={},
    )

    assert response.status_code == expected_status
    assert response.json()["detail"] == expected_detail


def test_list_conversations_success(
    api_client,
    identifiers,
    completed_task,
    monkeypatch,
):
    configure_completed_task(monkeypatch, completed_task)

    conversations = [
        make_conversation(identifiers),
    ]

    conversation_service = MagicMock()
    conversation_service.list_conversations.return_value = (
        conversations,
        1,
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.get(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/tasks/{identifiers['task_id']}/conversations"
        ),
        params={"offset": 0, "limit": 20},
    )

    assert response.status_code == 200
    body = response.json()

    assert body["total"] == 1
    assert len(body["conversations"]) == 1
    assert (
        body["conversations"][0]["id"]
        == str(identifiers["conversation_id"])
    )

    conversation_service.list_conversations.assert_called_once_with(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        offset=0,
        limit=20,
    )


def test_list_conversations_rejects_invalid_pagination(
    api_client,
    identifiers,
    completed_task,
    monkeypatch,
):
    configure_completed_task(monkeypatch, completed_task)

    response = api_client.get(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/tasks/{identifiers['task_id']}/conversations"
        ),
        params={"offset": -1, "limit": 500},
    )

    assert response.status_code == 422


def test_get_conversation_detail_success(
    api_client,
    identifiers,
    monkeypatch,
):
    conversation = make_conversation(identifiers)
    message = make_message(identifiers)

    conversation_service = MagicMock()
    conversation_service.get_conversation_detail.return_value = (
        conversation,
        [message],
        1,
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.get(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}"
        )
    )

    assert response.status_code == 200
    body = response.json()

    assert body["id"] == str(identifiers["conversation_id"])
    assert len(body["messages"]) == 1
    assert body["messages"][0]["role"] == "user"
    assert body["messages"][0]["content"] == (
        "What are the main findings?"
    )

    conversation_service.get_conversation_detail.assert_called_once()


def test_get_conversation_detail_not_found(
    api_client,
    identifiers,
    monkeypatch,
):
    conversation_service = MagicMock()
    conversation_service.get_conversation_detail.side_effect = (
        LookupError("Conversation not found")
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.get(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}"
        )
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Research conversation not found."
    )


def test_ask_conversation_success(
    api_client,
    identifiers,
    monkeypatch,
):
    from app.schemas.research_conversation import (
        ResearchConversationAskResponse,
    )

    user_message = make_message(
        identifiers,
        role="user",
        content="What are the main findings?",
    )
    assistant_message = make_message(
        identifiers,
        role="assistant",
        content="The research identifies three main findings.",
        message_index=1,
        message_id=identifiers["assistant_message_id"],
        citations=[
            {
                "source_id": "source-1",
                "chunk_id": "chunk-1",
                "quote": "An exact supporting quotation.",
            }
        ],
    )

    qa_response = ResearchConversationAskResponse(
        conversation_id=identifiers["conversation_id"],
        user_message=user_message,
        assistant_message=assistant_message,
        answer="The research identifies three main findings.",
        citations=[
            {
                "source_id": "source-1",
                "chunk_id": "chunk-1",
                "quote": "An exact supporting quotation.",
            }
        ],
        insufficient_evidence=False,
        limitations=[],
    )

    qa_service = MagicMock()
    qa_service.ask.return_value = qa_response

    monkeypatch.setattr(
        routes,
        "ResearchConversationQAService",
        lambda db: qa_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}/messages"
        ),
        json={"question": "What are the main findings?"},
    )

    assert response.status_code == 200
    body = response.json()

    assert body["conversation_id"] == str(
        identifiers["conversation_id"]
    )
    assert body["answer"] == (
        "The research identifies three main findings."
    )
    assert body["insufficient_evidence"] is False
    assert len(body["citations"]) == 1
    assert body["user_message"]["role"] == "user"
    assert body["assistant_message"]["role"] == "assistant"

    qa_service.ask.assert_called_once_with(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        question="What are the main findings?",
    )


def test_ask_conversation_rejects_invalid_question(
    api_client,
    identifiers,
    monkeypatch,
):
    qa_service = MagicMock()
    monkeypatch.setattr(
        routes,
        "ResearchConversationQAService",
        lambda db: qa_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}/messages"
        ),
        json={"question": " "},
    )

    assert response.status_code == 422
    qa_service.ask.assert_not_called()


def test_ask_conversation_not_found(
    api_client,
    identifiers,
    monkeypatch,
):
    qa_service = MagicMock()
    qa_service.ask.side_effect = LookupError(
        "Conversation not found"
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationQAService",
        lambda db: qa_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}/messages"
        ),
        json={"question": "Explain the research findings."},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Research conversation not found."
    )


def test_ask_conversation_rejects_unavailable_rag_index(
    api_client,
    identifiers,
    monkeypatch,
):
    qa_service = MagicMock()
    qa_service.ask.side_effect = ResearchRAGIndexNotReadyError(
        "Index unavailable"
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationQAService",
        lambda db: qa_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}/messages"
        ),
        json={"question": "Explain the research findings."},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Research index is not ready yet. Please try again later."
    )


def test_ask_conversation_maps_value_error_to_conflict(
    api_client,
    identifiers,
    monkeypatch,
):
    qa_service = MagicMock()
    qa_service.ask.side_effect = ValueError(
        "Archived conversations cannot receive messages."
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationQAService",
        lambda db: qa_service,
    )

    response = api_client.post(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}/messages"
        ),
        json={"question": "Explain the research findings."},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Archived conversations cannot receive messages."
    )


def test_update_conversation_success(
    api_client,
    identifiers,
    monkeypatch,
):
    conversation = make_conversation(
        identifiers,
        title="Updated research title",
        status="archived",
    )

    conversation_service = MagicMock()
    conversation_service.update_conversation.return_value = (
        conversation
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.patch(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}"
        ),
        json={
            "title": "Updated research title",
            "status": "archived",
        },
    )

    assert response.status_code == 200
    body = response.json()

    assert body["title"] == "Updated research title"
    assert body["status"] == "archived"

    conversation_service.update_conversation.assert_called_once_with(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        title="Updated research title",
        status="archived",
    )


def test_update_conversation_not_found(
    api_client,
    identifiers,
    monkeypatch,
):
    conversation_service = MagicMock()
    conversation_service.update_conversation.side_effect = (
        LookupError("Conversation not found")
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.patch(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}"
        ),
        json={"status": "archived"},
    )

    assert response.status_code == 404


def test_update_conversation_rejects_invalid_status(
    api_client,
    identifiers,
    monkeypatch,
):
    conversation_service = MagicMock()
    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.patch(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}"
        ),
        json={"status": "deleted"},
    )

    assert response.status_code == 422
    conversation_service.update_conversation.assert_not_called()


def test_delete_conversation_success(
    api_client,
    identifiers,
    monkeypatch,
):
    conversation_service = MagicMock()

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.delete(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}"
        )
    )

    assert response.status_code == 204
    assert response.content == b""

    conversation_service.delete_conversation.assert_called_once_with(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
    )


def test_delete_conversation_not_found(
    api_client,
    identifiers,
    monkeypatch,
):
    conversation_service = MagicMock()
    conversation_service.delete_conversation.side_effect = (
        LookupError("Conversation not found")
    )

    monkeypatch.setattr(
        routes,
        "ResearchConversationService",
        lambda db: conversation_service,
    )

    response = api_client.delete(
        (
            f"/api/v1/research-projects/{identifiers['project_id']}"
            f"/conversations/{identifiers['conversation_id']}"
        )
    )

    assert response.status_code == 404