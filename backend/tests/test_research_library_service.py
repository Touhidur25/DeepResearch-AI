
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.services.research_library_service as service_module
from app.schemas.research_library import (
    ResearchLibraryDetail,
    ResearchLibraryItem,
    ResearchLibraryListResponse,
    ResearchLibrarySaveResponse,
)
from app.services.research_library_service import ResearchLibraryService


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
LIBRARY_ITEM_ID = uuid.uuid4()

NOW = datetime.now(timezone.utc)

TASK = SimpleNamespace(
    id=TASK_ID,
    project_id=PROJECT_ID,
    topic="Artificial Intelligence Research",
    depth="advanced",
    mode="deep",
    output_language="english",
    additional_instructions="Focus on recent studies.",
    status="completed",
    progress=100,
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

LIBRARY_ITEM = SimpleNamespace(
    id=LIBRARY_ITEM_ID,
    user_id=USER_ID,
    task_id=TASK_ID,
    created_at=NOW,
)

ROW = (LIBRARY_ITEM, TASK, PROJECT, RESULT)
SAVE_ROW = (TASK, PROJECT, RESULT)


@pytest.fixture
def library_service(monkeypatch):
    repository = MagicMock()

    class FakeResearchLibraryRepository:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(repository, name)

    monkeypatch.setattr(
        service_module,
        "ResearchLibraryRepository",
        FakeResearchLibraryRepository,
    )

    service = ResearchLibraryService(MagicMock())

    return service, repository


def test_list_library_returns_mapped_items(library_service):
    service, repository = library_service
    repository.list_items.return_value = ([ROW], 1)

    response = service.list_library(USER_ID)

    assert isinstance(response, ResearchLibraryListResponse)
    assert response.total == 1
    assert response.offset == 0
    assert response.limit == 20
    assert response.has_more is False
    assert len(response.items) == 1

    item = response.items[0]

    assert isinstance(item, ResearchLibraryItem)
    assert item.id == LIBRARY_ITEM_ID
    assert item.task_id == TASK_ID
    assert item.project_id == PROJECT_ID
    assert item.project_title == PROJECT.title
    assert item.topic == TASK.topic
    assert item.mode == "deep"
    assert item.depth == "advanced"
    assert item.status == "completed"
    assert item.saved_at == NOW
    assert item.result_created_at == RESULT.created_at


def test_list_library_forwards_all_filters(library_service):
    service, repository = library_service

    date_from = NOW - timedelta(days=7)
    date_to = NOW

    repository.list_items.return_value = ([], 0)

    service.list_library(
        USER_ID,
        query="AI",
        project_id=PROJECT_ID,
        mode="deep",
        depth="advanced",
        date_from=date_from,
        date_to=date_to,
        sort_order="asc",
        offset=10,
        limit=5,
    )

    repository.list_items.assert_called_once_with(
        user_id=USER_ID,
        query="AI",
        project_id=PROJECT_ID,
        mode="deep",
        depth="advanced",
        date_from=date_from,
        date_to=date_to,
        sort_order="asc",
        offset=10,
        limit=5,
    )


def test_list_library_calculates_has_more(library_service):
    service, repository = library_service
    repository.list_items.return_value = ([ROW, ROW], 10)

    response = service.list_library(
        USER_ID,
        offset=2,
        limit=5,
    )

    assert response.total == 10
    assert response.offset == 2
    assert response.limit == 5
    assert response.has_more is True
    assert len(response.items) == 2


def test_list_library_returns_empty_response(library_service):
    service, repository = library_service
    repository.list_items.return_value = ([], 0)

    response = service.list_library(USER_ID)

    assert response.total == 0
    assert response.items == []
    assert response.has_more is False


def test_list_library_rejects_invalid_date_range(library_service):
    service, repository = library_service

    with pytest.raises(ValueError, match="date_from"):
        service.list_library(
            USER_ID,
            date_from=NOW,
            date_to=NOW - timedelta(days=1),
        )

    repository.list_items.assert_not_called()


def test_list_library_accepts_equal_date_range(library_service):
    service, repository = library_service
    repository.list_items.return_value = ([], 0)

    response = service.list_library(
        USER_ID,
        date_from=NOW,
        date_to=NOW,
    )

    assert response.total == 0
    repository.list_items.assert_called_once()


def test_save_research_returns_saved_item(library_service):
    service, repository = library_service

    repository.get_item_by_task.return_value = None
    repository.get_task_for_save.return_value = SAVE_ROW
    repository.create_item.return_value = LIBRARY_ITEM

    response = service.save_research(TASK_ID, USER_ID)

    assert isinstance(response, ResearchLibrarySaveResponse)
    assert response.item.id == LIBRARY_ITEM_ID
    assert response.item.task_id == TASK_ID
    assert response.item.topic == TASK.topic
    assert "successfully" in response.message

    repository.get_item_by_task.assert_called_once_with(
        task_id=TASK_ID,
        user_id=USER_ID,
    )

    repository.create_item.assert_called_once_with(
        user_id=USER_ID,
        task_id=TASK_ID,
    )


def test_save_research_rejects_duplicate(library_service):
    service, repository = library_service
    repository.get_item_by_task.return_value = LIBRARY_ITEM

    with pytest.raises(ValueError, match="already saved"):
        service.save_research(TASK_ID, USER_ID)

    repository.get_task_for_save.assert_not_called()
    repository.create_item.assert_not_called()


def test_save_research_rejects_missing_task(library_service):
    service, repository = library_service
    repository.get_item_by_task.return_value = None
    repository.get_task_for_save.return_value = None

    with pytest.raises(LookupError, match="not found"):
        service.save_research(TASK_ID, USER_ID)

    repository.create_item.assert_not_called()


def test_save_research_rejects_incomplete_task(library_service):
    service, repository = library_service

    incomplete_task = SimpleNamespace(
        **{
            **TASK.__dict__,
            "status": "running",
        }
    )

    repository.get_item_by_task.return_value = None
    repository.get_task_for_save.return_value = (
        incomplete_task,
        PROJECT,
        RESULT,
    )

    with pytest.raises(ValueError, match="Only completed"):
        service.save_research(TASK_ID, USER_ID)

    repository.create_item.assert_not_called()


def test_save_research_rejects_invalid_result(library_service):
    service, repository = library_service

    invalid_result = SimpleNamespace(
        result=["not", "a", "dictionary"],
        created_at=NOW,
        updated_at=NOW,
    )

    repository.get_item_by_task.return_value = None
    repository.get_task_for_save.return_value = (
        TASK,
        PROJECT,
        invalid_result,
    )

    with pytest.raises(ValueError, match="invalid format"):
        service.save_research(TASK_ID, USER_ID)

    repository.create_item.assert_not_called()


def test_save_research_rejects_empty_result(library_service):
    service, repository = library_service

    empty_result = SimpleNamespace(
        result={},
        created_at=NOW,
        updated_at=NOW,
    )

    repository.get_item_by_task.return_value = None
    repository.get_task_for_save.return_value = (
        TASK,
        PROJECT,
        empty_result,
    )

    with pytest.raises(ValueError, match="empty"):
        service.save_research(TASK_ID, USER_ID)

    repository.create_item.assert_not_called()


def test_get_library_detail_returns_complete_result(library_service):
    service, repository = library_service
    repository.get_item_detail.return_value = ROW

    response = service.get_library_detail(TASK_ID, USER_ID)

    assert isinstance(response, ResearchLibraryDetail)
    assert response.id == LIBRARY_ITEM_ID
    assert response.task_id == TASK_ID
    assert response.project_title == PROJECT.title
    assert response.additional_instructions == (
        TASK.additional_instructions
    )
    assert response.result == RESULT.result
    assert response.result_created_at == RESULT.created_at
    assert response.result_updated_at == RESULT.updated_at

    repository.get_item_detail.assert_called_once_with(
        task_id=TASK_ID,
        user_id=USER_ID,
    )


def test_get_library_detail_raises_when_not_found(library_service):
    service, repository = library_service
    repository.get_item_detail.return_value = None

    with pytest.raises(LookupError, match="not found"):
        service.get_library_detail(TASK_ID, USER_ID)


def test_remove_research_deletes_library_item(library_service):
    service, repository = library_service
    repository.get_item_by_task.return_value = LIBRARY_ITEM

    response = service.remove_research(TASK_ID, USER_ID)

    assert response.task_id == TASK_ID
    assert "successfully" in response.message

    repository.delete_item.assert_called_once_with(LIBRARY_ITEM)


def test_remove_research_raises_when_not_found(library_service):
    service, repository = library_service
    repository.get_item_by_task.return_value = None

    with pytest.raises(LookupError, match="not found"):
        service.remove_research(TASK_ID, USER_ID)

    repository.delete_item.assert_not_called()
