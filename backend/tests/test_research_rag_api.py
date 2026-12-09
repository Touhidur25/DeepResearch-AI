
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.api.v1.routes.research_rag as route_module
from app.schemas.research_rag import ResearchRAGResponse
from app.services.research_rag_service import (
    ResearchRAGIndexNotReadyError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
)


PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
USER_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)
DB = MagicMock()

TASK = SimpleNamespace(
    id=TASK_ID,
    status="completed",
    topic="Artificial Intelligence Research",
    output_language="english",
)

PAYLOAD = SimpleNamespace(
    question="How can AI improve research?",
    top_k=8,
)

RAG_RESPONSE = ResearchRAGResponse(
    task_id=str(TASK_ID),
    question=PAYLOAD.question,
    answer="AI can improve research efficiency.",
    sufficient_evidence=True,
    citations=[],
    limitations=[],
    retrieved_chunk_count=2,
)


@pytest.fixture
def api_services(monkeypatch):
    task_service = MagicMock()
    task_service.get_task.return_value = TASK

    rag_service = MagicMock()
    rag_service.ask.return_value = RAG_RESPONSE

    class FakeResearchTaskService:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(task_service, name)

    class FakeResearchRAGService:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(rag_service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchTaskService",
        FakeResearchTaskService,
    )

    monkeypatch.setattr(
        route_module,
        "ResearchRAGService",
        FakeResearchRAGService,
    )

    return task_service, rag_service


def test_query_endpoint_returns_rag_answer(api_services):
    task_service, rag_service = api_services

    result = route_module.ask_about_research(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        payload=PAYLOAD,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result is RAG_RESPONSE

    task_service.get_task.assert_called_once_with(
        task_id=TASK_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    rag_service.ask.assert_called_once_with(
        task_id=str(TASK_ID),
        question=PAYLOAD.question,
        top_k=PAYLOAD.top_k,
        topic=TASK.topic,
        output_language=TASK.output_language,
    )


@pytest.mark.parametrize(
    "error",
    [
        ResearchProjectNotFoundError("Project not found."),
        ResearchTaskNotFoundError("Task not found."),
    ],
)
def test_query_endpoint_rejects_unowned_task(
    api_services,
    error,
):
    task_service, rag_service = api_services
    task_service.get_task.side_effect = error

    with pytest.raises(HTTPException) as exc_info:
        route_module.ask_about_research(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            payload=PAYLOAD,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404
    rag_service.ask.assert_not_called()


@pytest.mark.parametrize(
    "task_status",
    [
        "pending",
        "queued",
        "running",
        "failed",
        "cancelled",
    ],
)
def test_query_endpoint_rejects_incomplete_task(
    api_services,
    task_status,
):
    task_service, rag_service = api_services

    task_service.get_task.return_value = SimpleNamespace(
        id=TASK_ID,
        status=task_status,
        topic=TASK.topic,
        output_language=TASK.output_language,
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.ask_about_research(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            payload=PAYLOAD,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 409
    rag_service.ask.assert_not_called()


def test_query_endpoint_returns_409_when_index_is_not_ready(
    api_services,
):
    _, rag_service = api_services

    rag_service.ask.side_effect = ResearchRAGIndexNotReadyError(
        "Research index is not ready."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.ask_about_research(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            payload=PAYLOAD,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 409


def test_query_endpoint_does_not_hide_unexpected_errors(
    api_services,
):
    _, rag_service = api_services

    rag_service.ask.side_effect = RuntimeError(
        "Unexpected retrieval error."
    )

    with pytest.raises(RuntimeError):
        route_module.ask_about_research(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            payload=PAYLOAD,
            current_user=CURRENT_USER,
            db=DB,
        )
