
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.services.research_history_service as service_module
from app.schemas.research_history import (
    ResearchHistoryDetail,
    ResearchHistoryItem,
)
from app.services.research_history_service import ResearchHistoryService


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()

NOW = datetime.now(timezone.utc)

TASK = SimpleNamespace(
    id=TASK_ID,
    project_id=PROJECT_ID,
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
)

PROJECT = SimpleNamespace(
    id=PROJECT_ID,
    title="AI Research Project",
    user_id=USER_ID,
)

RESULT = SimpleNamespace(
    task_id=TASK_ID,
    result={
        "summary": "Research summary",
        "findings": [
            {"claim": "AI improves productivity."}
        ],
    },
    created_at=NOW,
    updated_at=NOW,
)

ROW_WITH_RESULT = (TASK, PROJECT, RESULT)
ROW_WITHOUT_RESULT = (TASK, PROJECT, None)


@pytest.fixture
def history_service(monkeypatch):
    repository = MagicMock()

    class FakeResearchHistoryRepository:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(repository, name)

    monkeypatch.setattr(
        service_module,
        "ResearchHistoryRepository",
        FakeResearchHistoryRepository,
    )

    service = ResearchHistoryService(MagicMock())

    return service, repository


def test_list_history_returns_mapped_items(history_service):
    service, repository = history_service
    repository.list_history.return_value = (
        [ROW_WITH_RESULT],
        1,
    )

    response = service.list_history(USER_ID)

    assert response.total == 1
    assert response.offset == 0
    assert response.limit == 20
    assert response.has_more is False
    assert len(response.items) == 1

    item = response.items[0]

    assert isinstance(item, ResearchHistoryItem)
    assert item.id == TASK_ID
    assert item.project_id == PROJECT_ID
    assert item.project_title == PROJECT.title
    assert item.topic == TASK.topic
    assert item.status == "completed"
    assert item.result_available is True
    assert item.result_created_at == RESULT.created_at


def test_list_history_forwards_all_filters(history_service):
    service, repository = history_service

    date_from = NOW - timedelta(days=7)
    date_to = NOW

    repository.list_history.return_value = ([], 0)

    service.list_history(
        USER_ID,
        query="AI",
        status="completed",
        mode="deep",
        depth="advanced",
        date_from=date_from,
        date_to=date_to,
        sort_order="asc",
        offset=10,
        limit=5,
    )

    repository.list_history.assert_called_once_with(
        USER_ID,
        query="AI",
        status="completed",
        mode="deep",
        depth="advanced",
        date_from=date_from,
        date_to=date_to,
        sort_order="asc",
        offset=10,
        limit=5,
    )


def test_list_history_calculates_has_more(history_service):
    service, repository = history_service

    rows = [
        ROW_WITH_RESULT,
        ROW_WITH_RESULT,
    ]

    repository.list_history.return_value = (rows, 10)

    response = service.list_history(
        USER_ID,
        offset=2,
        limit=5,
    )

    assert response.total == 10
    assert response.offset == 2
    assert response.limit == 5
    assert response.has_more is True
    assert len(response.items) == 2


def test_list_history_without_results(history_service):
    service, repository = history_service
    repository.list_history.return_value = (
        [ROW_WITHOUT_RESULT],
        1,
    )

    response = service.list_history(USER_ID)

    item = response.items[0]

    assert item.result_available is False
    assert item.result_created_at is None


def test_list_history_returns_empty_response(history_service):
    service, repository = history_service
    repository.list_history.return_value = ([], 0)

    response = service.list_history(USER_ID)

    assert response.total == 0
    assert response.items == []
    assert response.has_more is False


def test_list_history_rejects_invalid_date_range(history_service):
    service, repository = history_service

    with pytest.raises(ValueError, match="date_from"):
        service.list_history(
            USER_ID,
            date_from=NOW,
            date_to=NOW - timedelta(days=1),
        )

    repository.list_history.assert_not_called()


def test_list_history_accepts_equal_date_range(history_service):
    service, repository = history_service
    repository.list_history.return_value = ([], 0)

    response = service.list_history(
        USER_ID,
        date_from=NOW,
        date_to=NOW,
    )

    assert response.total == 0
    repository.list_history.assert_called_once()


def test_get_history_detail_returns_complete_result(history_service):
    service, repository = history_service
    repository.get_history_detail.return_value = ROW_WITH_RESULT

    response = service.get_history_detail(
        task_id=TASK_ID,
        user_id=USER_ID,
    )

    assert isinstance(response, ResearchHistoryDetail)
    assert response.id == TASK_ID
    assert response.project_id == PROJECT_ID
    assert response.project_title == PROJECT.title
    assert response.additional_instructions == (
        TASK.additional_instructions
    )
    assert response.result_available is True
    assert response.result == RESULT.result
    assert response.result_created_at == RESULT.created_at
    assert response.result_updated_at == RESULT.updated_at

    repository.get_history_detail.assert_called_once_with(
        task_id=TASK_ID,
        user_id=USER_ID,
    )


def test_get_history_detail_without_result(history_service):
    service, repository = history_service
    repository.get_history_detail.return_value = ROW_WITHOUT_RESULT

    response = service.get_history_detail(
        task_id=TASK_ID,
        user_id=USER_ID,
    )

    assert response.result_available is False
    assert response.result is None
    assert response.result_created_at is None
    assert response.result_updated_at is None


def test_get_history_detail_raises_when_not_found(history_service):
    service, repository = history_service
    repository.get_history_detail.return_value = None

    with pytest.raises(
        LookupError,
        match="Research history item not found",
    ):
        service.get_history_detail(
            task_id=TASK_ID,
            user_id=USER_ID,
        )


def test_get_history_detail_passes_user_id_to_repository(
    history_service,
):
    service, repository = history_service
    repository.get_history_detail.return_value = ROW_WITH_RESULT

    another_user_id = uuid.uuid4()

    service.get_history_detail(
        task_id=TASK_ID,
        user_id=another_user_id,
    )

    repository.get_history_detail.assert_called_once_with(
        task_id=TASK_ID,
        user_id=another_user_id,
    )
