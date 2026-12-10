
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.api.v1.routes.research_library as route_module
from app.schemas.research_library import (
    ResearchLibraryDeleteResponse,
    ResearchLibraryDetail,
    ResearchLibraryItem,
    ResearchLibraryListResponse,
    ResearchLibrarySaveResponse,
)


USER_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
LIBRARY_ITEM_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)

NOW = datetime.now(timezone.utc)

ITEM = ResearchLibraryItem(
    id=LIBRARY_ITEM_ID,
    task_id=TASK_ID,
    project_id=PROJECT_ID,
    project_title="AI Research Project",
    topic="Artificial Intelligence Research",
    depth="advanced",
    mode="deep",
    output_language="english",
    status="completed",
    progress=100,
    saved_at=NOW,
    research_completed_at=NOW,
    result_created_at=NOW,
)

LIST_RESPONSE = ResearchLibraryListResponse(
    total=1,
    offset=0,
    limit=20,
    has_more=False,
    items=[ITEM],
)

DETAIL_RESPONSE = ResearchLibraryDetail(
    **ITEM.model_dump(),
    additional_instructions="Focus on recent studies.",
    result_updated_at=NOW,
    result={"summary": "Research summary"},
)

SAVE_RESPONSE = ResearchLibrarySaveResponse(
    message="Research saved to your library successfully.",
    item=ITEM,
)

DELETE_RESPONSE = ResearchLibraryDeleteResponse(
    message="Research removed from your library successfully.",
    task_id=TASK_ID,
)


@pytest.fixture
def api_services(monkeypatch):
    db = MagicMock()
    library_service = MagicMock()

    class FakeResearchLibraryService:
        def __init__(self, session):
            assert session is db

        def __getattr__(self, name):
            return getattr(library_service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchLibraryService",
        FakeResearchLibraryService,
    )

    return db, library_service


def test_get_research_library_returns_list(api_services):
    db, library_service = api_services
    library_service.list_library.return_value = LIST_RESPONSE

    response = route_module.get_research_library(
        query=None,
        project_id=None,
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
    assert response.items[0].task_id == TASK_ID

    library_service.list_library.assert_called_once_with(
        user_id=USER_ID,
        query=None,
        project_id=None,
        mode=None,
        depth=None,
        date_from=None,
        date_to=None,
        sort_order="desc",
        offset=0,
        limit=20,
    )


def test_get_research_library_forwards_filters(api_services):
    db, library_service = api_services
    library_service.list_library.return_value = LIST_RESPONSE

    response = route_module.get_research_library(
        query="AI",
        project_id=PROJECT_ID,
        mode="deep",
        depth="advanced",
        date_from=NOW,
        date_to=NOW,
        sort_order="asc",
        offset=5,
        limit=10,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.total == 1

    library_service.list_library.assert_called_once_with(
        user_id=USER_ID,
        query="AI",
        project_id=PROJECT_ID,
        mode="deep",
        depth="advanced",
        date_from=NOW,
        date_to=NOW,
        sort_order="asc",
        offset=5,
        limit=10,
    )


def test_get_research_library_handles_invalid_date_range(
    api_services,
):
    db, library_service = api_services

    library_service.list_library.side_effect = ValueError(
        "date_from must be earlier than or equal to date_to."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_library(
            query=None,
            project_id=None,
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


def test_get_research_library_uses_current_user(api_services):
    db, library_service = api_services
    library_service.list_library.return_value = LIST_RESPONSE

    another_user = SimpleNamespace(id=uuid.uuid4())

    route_module.get_research_library(
        query=None,
        project_id=None,
        mode=None,
        depth=None,
        date_from=None,
        date_to=None,
        sort_order="desc",
        offset=0,
        limit=20,
        current_user=another_user,
        db=db,
    )

    assert library_service.list_library.call_args.kwargs[
        "user_id"
    ] == another_user.id


def test_save_research_returns_created_response(api_services):
    db, library_service = api_services
    library_service.save_research.return_value = SAVE_RESPONSE

    response = route_module.save_research_to_library(
        task_id=TASK_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.item.task_id == TASK_ID
    assert "successfully" in response.message

    library_service.save_research.assert_called_once_with(
        task_id=TASK_ID,
        user_id=USER_ID,
    )


def test_save_research_returns_404_when_not_found(api_services):
    db, library_service = api_services

    library_service.save_research.side_effect = LookupError(
        "Completed research with a saved result was not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.save_research_to_library(
            task_id=TASK_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404


def test_save_research_returns_409_for_duplicate(api_services):
    db, library_service = api_services

    library_service.save_research.side_effect = ValueError(
        "This research is already saved in your library."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.save_research_to_library(
            task_id=TASK_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 409
    assert "already saved" in exc_info.value.detail


def test_save_research_returns_409_for_incomplete_task(
    api_services,
):
    db, library_service = api_services

    library_service.save_research.side_effect = ValueError(
        "Only completed research can be saved to the library."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.save_research_to_library(
            task_id=TASK_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 409
    assert "completed" in exc_info.value.detail


def test_get_research_library_detail_returns_detail(api_services):
    db, library_service = api_services
    library_service.get_library_detail.return_value = DETAIL_RESPONSE

    response = route_module.get_research_library_detail(
        task_id=TASK_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.task_id == TASK_ID
    assert response.result == {"summary": "Research summary"}
    assert response.result_updated_at == NOW

    library_service.get_library_detail.assert_called_once_with(
        task_id=TASK_ID,
        user_id=USER_ID,
    )


def test_get_research_library_detail_returns_404(api_services):
    db, library_service = api_services

    library_service.get_library_detail.side_effect = LookupError(
        "Research library item not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_library_detail(
            task_id=TASK_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()


def test_get_research_library_detail_uses_current_user(
    api_services,
):
    db, library_service = api_services
    library_service.get_library_detail.return_value = DETAIL_RESPONSE

    another_user = SimpleNamespace(id=uuid.uuid4())

    route_module.get_research_library_detail(
        task_id=TASK_ID,
        current_user=another_user,
        db=db,
    )

    library_service.get_library_detail.assert_called_once_with(
        task_id=TASK_ID,
        user_id=another_user.id,
    )


def test_remove_research_returns_success_response(api_services):
    db, library_service = api_services
    library_service.remove_research.return_value = DELETE_RESPONSE

    response = route_module.remove_research_from_library(
        task_id=TASK_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.task_id == TASK_ID
    assert "successfully" in response.message

    library_service.remove_research.assert_called_once_with(
        task_id=TASK_ID,
        user_id=USER_ID,
    )


def test_remove_research_returns_404_when_not_found(api_services):
    db, library_service = api_services

    library_service.remove_research.side_effect = LookupError(
        "Research library item not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.remove_research_from_library(
            task_id=TASK_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404


def test_remove_research_uses_current_user(api_services):
    db, library_service = api_services
    library_service.remove_research.return_value = DELETE_RESPONSE

    another_user = SimpleNamespace(id=uuid.uuid4())

    route_module.remove_research_from_library(
        task_id=TASK_ID,
        current_user=another_user,
        db=db,
    )

    library_service.remove_research.assert_called_once_with(
        task_id=TASK_ID,
        user_id=another_user.id,
    )
