
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import app.api.v1.routes.research_memories as route_module
from app.models.research_project import ResearchProject
from app.schemas.research_memory import (
    ResearchMemorySearchRequest,
)


PROJECT_ID = uuid.uuid4()
OTHER_PROJECT_ID = uuid.uuid4()
USER_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
MEMORY_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)

PROJECT = SimpleNamespace(
    id=PROJECT_ID,
    user_id=USER_ID,
)

PAYLOAD = ResearchMemorySearchRequest(
    query="Artificial intelligence research",
    limit=8,
)

MEMORIES = [
    {
        "memory_id": str(MEMORY_ID),
        "memory_type": "finding",
        "content": "Previous research identified scalability issues.",
        "confidence": 0.95,
        "similarity": 0.88,
        "source_references": [
            {
                "source_id": "source-1",
                "title": "AI Research",
            }
        ],
        "source_task_id": str(TASK_ID),
    },
    {
        "memory_id": str(uuid.uuid4()),
        "memory_type": "open_question",
        "content": "How can scalability be improved?",
        "confidence": 0.8,
        "similarity": 0.76,
        "source_references": [],
        "source_task_id": str(TASK_ID),
    },
]


@pytest.fixture
def api_services(monkeypatch):
    db = MagicMock()

    query = db.query.return_value
    filtered_query = query.filter.return_value
    filtered_query.first.return_value = PROJECT

    retrieval_service = MagicMock()
    retrieval_service.retrieve_project_memories.return_value = MEMORIES

    class FakeResearchMemoryRetrievalService:
        def __init__(self, session):
            assert session is db

        def __getattr__(self, name):
            return getattr(retrieval_service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchMemoryRetrievalService",
        FakeResearchMemoryRetrievalService,
    )

    return db, retrieval_service, filtered_query


def test_search_endpoint_returns_project_memories(api_services):
    db, retrieval_service, filtered_query = api_services

    result = route_module.search_project_memories(
        project_id=PROJECT_ID,
        payload=PAYLOAD,
        db=db,
        current_user=CURRENT_USER,
    )

    assert result.project_id == PROJECT_ID
    assert result.query == PAYLOAD.query
    assert result.total == 2
    assert len(result.memories) == 2

    assert result.memories[0].id == MEMORY_ID
    assert result.memories[0].task_id == TASK_ID
    assert result.memories[0].memory_type == "finding"
    assert result.memories[0].confidence == 0.95
    assert result.memories[0].similarity == 0.88

    retrieval_service.retrieve_project_memories.assert_called_once_with(
        project_id=PROJECT_ID,
        topic=PAYLOAD.query,
        limit=PAYLOAD.limit,
    )

    db.query.assert_called_once_with(ResearchProject)
    filtered_query.first.assert_called_once()


def test_search_endpoint_filters_by_memory_type(api_services):
    db, retrieval_service, _ = api_services

    payload = ResearchMemorySearchRequest(
        query="Artificial intelligence research",
        limit=8,
        memory_type="finding",
    )

    result = route_module.search_project_memories(
        project_id=PROJECT_ID,
        payload=payload,
        db=db,
        current_user=CURRENT_USER,
    )

    assert result.total == 1
    assert result.memories[0].memory_type == "finding"

    retrieval_service.retrieve_project_memories.assert_called_once()


def test_search_endpoint_rejects_unowned_project(api_services):
    db, retrieval_service, filtered_query = api_services
    filtered_query.first.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        route_module.search_project_memories(
            project_id=OTHER_PROJECT_ID,
            payload=PAYLOAD,
            db=db,
            current_user=CURRENT_USER,
        )

    assert exc_info.value.status_code == 404
    retrieval_service.retrieve_project_memories.assert_not_called()


def test_search_endpoint_returns_empty_result(api_services):
    db, retrieval_service, _ = api_services
    retrieval_service.retrieve_project_memories.return_value = []

    result = route_module.search_project_memories(
        project_id=PROJECT_ID,
        payload=PAYLOAD,
        db=db,
        current_user=CURRENT_USER,
    )

    assert result.total == 0
    assert result.memories == []


def test_search_endpoint_handles_retrieval_failure(api_services):
    db, retrieval_service, _ = api_services

    retrieval_service.retrieve_project_memories.side_effect = (
        RuntimeError("Embedding service unavailable.")
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.search_project_memories(
            project_id=PROJECT_ID,
            payload=PAYLOAD,
            db=db,
            current_user=CURRENT_USER,
        )

    assert exc_info.value.status_code == 503


@pytest.mark.parametrize(
    "query",
    [
        "",
        "ab",
    ],
)
def test_search_request_rejects_short_query(query):
    with pytest.raises(ValidationError):
        ResearchMemorySearchRequest(query=query)


@pytest.mark.parametrize(
    "limit",
    [
        0,
        21,
    ],
)
def test_search_request_rejects_invalid_limit(limit):
    with pytest.raises(ValidationError):
        ResearchMemorySearchRequest(
            query="AI research",
            limit=limit,
        )


def test_search_request_rejects_invalid_memory_type():
    with pytest.raises(ValidationError):
        ResearchMemorySearchRequest(
            query="AI research",
            memory_type="invalid",
        )


def test_search_request_accepts_valid_memory_type():
    payload = ResearchMemorySearchRequest(
        query="AI research",
        memory_type="conclusion",
    )

    assert payload.memory_type == "conclusion"
