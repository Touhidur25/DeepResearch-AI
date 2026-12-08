
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.api.v1.routes.knowledge_graph as route_module
from app.services.knowledge_graph_query_service import (
    KnowledgeGraphEntityNotFoundError,
    KnowledgeGraphRelationshipNotFoundError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
)


PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
USER_ID = uuid.uuid4()
ENTITY_ID = uuid.uuid4()
RELATIONSHIP_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)
DB = MagicMock()


@pytest.fixture
def api_services(monkeypatch):
    task_service = MagicMock()
    query_service = MagicMock()

    class FakeResearchTaskService:
        def __init__(self, db):
            self.db = db

        def get_task(self, **kwargs):
            return task_service.get_task(**kwargs)

    class FakeKnowledgeGraphQueryService:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(query_service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchTaskService",
        FakeResearchTaskService,
    )
    monkeypatch.setattr(
        route_module,
        "KnowledgeGraphQueryService",
        FakeKnowledgeGraphQueryService,
    )

    return task_service, query_service


def assert_ownership_checked(task_service):
    task_service.get_task.assert_called_once_with(
        task_id=TASK_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


def test_overview_endpoint_checks_ownership_and_returns_result(
    api_services,
):
    task_service, query_service = api_services

    expected = {"entity_count": 2}
    query_service.get_overview.return_value = expected

    result = route_module.get_knowledge_graph_overview(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result == expected
    assert_ownership_checked(task_service)
    query_service.get_overview.assert_called_once_with(TASK_ID)


def test_entities_endpoint_passes_filters_and_pagination(
    api_services,
):
    task_service, query_service = api_services

    expected = {"items": [], "total": 0}
    query_service.get_entities.return_value = expected

    result = route_module.get_knowledge_graph_entities(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        offset=10,
        limit=5,
        entity_type="technology",
        search="python",
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result == expected
    assert_ownership_checked(task_service)

    query_service.get_entities.assert_called_once_with(
        task_id=TASK_ID,
        offset=10,
        limit=5,
        entity_type="technology",
        search="python",
    )


def test_entity_detail_endpoint_returns_entity(
    api_services,
):
    task_service, query_service = api_services

    expected = {"id": ENTITY_ID}
    query_service.get_entity.return_value = expected

    result = route_module.get_knowledge_graph_entity(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        entity_id=ENTITY_ID,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result == expected
    assert_ownership_checked(task_service)

    query_service.get_entity.assert_called_once_with(
        task_id=TASK_ID,
        entity_id=ENTITY_ID,
    )


def test_entity_detail_endpoint_returns_404_when_missing(
    api_services,
):
    task_service, query_service = api_services

    query_service.get_entity.side_effect = (
        KnowledgeGraphEntityNotFoundError(
            "Knowledge graph entity not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_knowledge_graph_entity(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            entity_id=ENTITY_ID,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404
    assert_ownership_checked(task_service)


def test_relationships_endpoint_passes_filters(
    api_services,
):
    task_service, query_service = api_services

    expected = {"items": [], "total": 0}
    query_service.get_relationships.return_value = expected

    result = route_module.get_knowledge_graph_relationships(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        offset=5,
        limit=10,
        relation_type="supports",
        entity_id=ENTITY_ID,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result == expected
    assert_ownership_checked(task_service)

    query_service.get_relationships.assert_called_once_with(
        task_id=TASK_ID,
        offset=5,
        limit=10,
        relation_type="supports",
        entity_id=ENTITY_ID,
    )


def test_relationship_detail_endpoint_returns_relationship(
    api_services,
):
    task_service, query_service = api_services

    expected = {"id": RELATIONSHIP_ID}
    query_service.get_relationship.return_value = expected

    result = route_module.get_knowledge_graph_relationship(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        relationship_id=RELATIONSHIP_ID,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result == expected
    assert_ownership_checked(task_service)

    query_service.get_relationship.assert_called_once_with(
        task_id=TASK_ID,
        relationship_id=RELATIONSHIP_ID,
    )


def test_relationship_detail_endpoint_returns_404_when_missing(
    api_services,
):
    task_service, query_service = api_services

    query_service.get_relationship.side_effect = (
        KnowledgeGraphRelationshipNotFoundError(
            "Knowledge graph relationship not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_knowledge_graph_relationship(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            relationship_id=RELATIONSHIP_ID,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404
    assert_ownership_checked(task_service)


@pytest.mark.parametrize(
    "error",
    [
        ResearchProjectNotFoundError("Project not found."),
        ResearchTaskNotFoundError("Task not found."),
    ],
)
def test_overview_returns_404_when_project_or_task_is_not_owned(
    api_services,
    error,
):
    task_service, query_service = api_services

    task_service.get_task.side_effect = error

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_knowledge_graph_overview(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404
    query_service.get_overview.assert_not_called()


def test_entities_endpoint_returns_404_when_task_is_not_owned(
    api_services,
):
    task_service, query_service = api_services

    task_service.get_task.side_effect = ResearchTaskNotFoundError(
        "Task not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_knowledge_graph_entities(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            offset=0,
            limit=20,
            entity_type=None,
            search=None,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404
    query_service.get_entities.assert_not_called()


def test_relationships_endpoint_returns_404_when_project_is_not_owned(
    api_services,
):
    task_service, query_service = api_services

    task_service.get_task.side_effect = ResearchProjectNotFoundError(
        "Project not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_knowledge_graph_relationships(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            offset=0,
            limit=20,
            relation_type=None,
            entity_id=None,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404
    query_service.get_relationships.assert_not_called()
