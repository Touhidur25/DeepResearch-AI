
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.api.v1.routes.research_history as route_module
from app.schemas.research_history import (
    ResearchHistoryDetail,
    ResearchHistoryItem,
    ResearchHistoryListResponse,
)


USER_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)

NOW = datetime.now(timezone.utc)

ITEM = ResearchHistoryItem(
    id=TASK_ID,
    project_id=PROJECT_ID,
    project_title="AI Research Project",
    topic="Artificial Intelligence Research",
    depth="advanced",
    mode="deep",
    output_language="english",
    max_sources=20,
    status="completed",
    progress=100,
    created_at=NOW,
    updated_at=NOW,
    result_available=True,
    result_created_at=NOW,
)

LIST_RESPONSE = ResearchHistoryListResponse(
    total=1,
    offset=0,
    limit=20,
    has_more=False,
    items=[ITEM],
)

DETAIL_RESPONSE = ResearchHistoryDetail(
    id=TASK_ID,
    project_id=PROJECT_ID,
    project_title="AI Research Project",
    topic="Artificial Intelligence Research",
    depth="advanced",
    mode="deep",
    output_language="english",
    max_sources=20,
    additional_instructions="Focus on recent studies.",
    status="completed",
    progress=100,
    created_at=NOW,
    updated_at=NOW,
    result_available=True,
    result_created_at=NOW,
    result_updated_at=NOW,
    result={"summary": "Research summary"},
)


@pytest.fixture
def api_services(monkeypatch):
    db = MagicMock()
    history_service = MagicMock()

    class FakeResearchHistoryService:
        def __init__(self, session):
            assert session is db

        def __getattr__(self, name):
            return getattr(history_service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchHistoryService",
        FakeResearchHistoryService,
    )

    return db, history_service


def test_get_research_history_returns_list(api_services):
    db, history_service = api_services
    history_service.list_history.return_value = LIST_RESPONSE

    response = route_module.get_research_history(
        query=None,
        task_status=None,
        mode=None,
        depth=None,
        date_from=None,
        date_to=None,
        sort_order="desc",
        offset=0,
        limit=20,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.total == 1
    assert len(response.items) == 1
    assert response.items[0].id == TASK_ID

    history_service.list_history.assert_called_once_with(
        user_id=USER_ID,
        query=None,
        status=None,
        mode=None,
        depth=None,
        date_from=None,
        date_to=None,
        sort_order="desc",
        offset=0,
        limit=20,
    )


def test_get_research_history_forwards_filters(api_services):
    db, history_service = api_services
    history_service.list_history.return_value = LIST_RESPONSE

    date_from = NOW
    date_to = NOW

    response = route_module.get_research_history(
        query="AI",
        task_status="completed",
        mode="deep",
        depth="advanced",
        date_from=date_from,
        date_to=date_to,
        sort_order="asc",
        offset=5,
        limit=10,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.total == 1

    history_service.list_history.assert_called_once_with(
        user_id=USER_ID,
        query="AI",
        status="completed",
        mode="deep",
        depth="advanced",
        date_from=date_from,
        date_to=date_to,
        sort_order="asc",
        offset=5,
        limit=10,
    )


def test_get_research_history_handles_invalid_date_range(
    api_services,
):
    db, history_service = api_services

    history_service.list_history.side_effect = ValueError(
        "date_from must be earlier than or equal to date_to."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_history(
            query=None,
            task_status=None,
            mode=None,
            depth=None,
            date_from=NOW,
            date_to=NOW,
            sort_order="desc",
            offset=0,
            limit=20,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 422
    assert "date_from" in exc_info.value.detail


def test_get_research_history_detail_returns_detail(api_services):
    db, history_service = api_services
    history_service.get_history_detail.return_value = DETAIL_RESPONSE

    response = route_module.get_research_history_detail(
        task_id=TASK_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.id == TASK_ID
    assert response.result == {"summary": "Research summary"}
    assert response.result_available is True

    history_service.get_history_detail.assert_called_once_with(
        task_id=TASK_ID,
        user_id=USER_ID,
    )


def test_get_research_history_detail_returns_404_when_not_found(
    api_services,
):
    db, history_service = api_services

    history_service.get_history_detail.side_effect = LookupError(
        "Research history item not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_history_detail(
            task_id=TASK_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()


def test_get_research_history_detail_uses_current_user(
    api_services,
):
    db, history_service = api_services
    history_service.get_history_detail.return_value = DETAIL_RESPONSE

    another_user = SimpleNamespace(id=uuid.uuid4())

    route_module.get_research_history_detail(
        task_id=TASK_ID,
        current_user=another_user,
        db=db,
    )

    history_service.get_history_detail.assert_called_once_with(
        task_id=TASK_ID,
        user_id=another_user.id,
    )
