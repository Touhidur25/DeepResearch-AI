
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.api.v1.routes import research_updates as route_module
from app.schemas.research_updates import (
    ResearchUpdateItemListResponse,
    ResearchUpdateMonitorDeleteResponse,
    ResearchUpdateMonitorListResponse,
    ResearchUpdateMonitorResponse,
    ResearchUpdateReadResponse,
)


USER_ID = uuid.uuid4()
LIBRARY_ITEM_ID = uuid.uuid4()
MONITOR_ID = uuid.uuid4()
UPDATE_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
NOW = datetime.now(timezone.utc)

CURRENT_USER = SimpleNamespace(id=USER_ID)

MONITOR_RESPONSE = ResearchUpdateMonitorResponse(
    id=MONITOR_ID,
    library_item_id=LIBRARY_ITEM_ID,
    task_id=TASK_ID,
    project_id=PROJECT_ID,
    project_title="AI Research Project",
    topic="Artificial Intelligence",
    interval_hours=24,
    is_active=True,
    last_checked_at=None,
    next_check_at=NOW + timedelta(hours=24),
    created_at=NOW,
    updated_at=NOW,
)

MONITOR_LIST_RESPONSE = ResearchUpdateMonitorListResponse(
    total=1,
    offset=0,
    limit=20,
    has_more=False,
    items=[MONITOR_RESPONSE],
)

UPDATE_LIST_RESPONSE = ResearchUpdateItemListResponse(
    total=0,
    offset=0,
    limit=20,
    has_more=False,
    items=[],
)

DELETE_RESPONSE = ResearchUpdateMonitorDeleteResponse(
    message="Research update monitor deleted successfully.",
    library_item_id=LIBRARY_ITEM_ID,
)

READ_RESPONSE = ResearchUpdateReadResponse(
    message="Research update marked as read.",
    update_id=UPDATE_ID,
)


@pytest.fixture
def api_environment(monkeypatch):
    db = MagicMock()
    service = MagicMock()

    class FakeService:
        def __init__(self, session):
            assert session is db

        def __getattr__(self, name):
            return getattr(service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchUpdatesService",
        FakeService,
    )

    return db, service


def test_create_monitor_returns_response(api_environment):
    db, service = api_environment
    service.create_monitor.return_value = MONITOR_RESPONSE

    response = route_module.create_research_update_monitor(
        library_item_id=LIBRARY_ITEM_ID,
        payload=SimpleNamespace(interval_hours=12),
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.id == MONITOR_ID

    service.create_monitor.assert_called_once_with(
        library_item_id=LIBRARY_ITEM_ID,
        user_id=USER_ID,
        interval_hours=12,
    )


def test_create_monitor_returns_404(api_environment):
    db, service = api_environment
    service.create_monitor.side_effect = LookupError(
        "Saved research was not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.create_research_update_monitor(
            library_item_id=LIBRARY_ITEM_ID,
            payload=SimpleNamespace(interval_hours=24),
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404


def test_create_monitor_returns_409_for_duplicate(api_environment):
    db, service = api_environment
    service.create_monitor.side_effect = ValueError(
        "An update monitor already exists."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.create_research_update_monitor(
            library_item_id=LIBRARY_ITEM_ID,
            payload=SimpleNamespace(interval_hours=24),
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 409


def test_list_monitors_forwards_filters(api_environment):
    db, service = api_environment
    service.list_monitors.return_value = MONITOR_LIST_RESPONSE

    response = route_module.list_research_update_monitors(
        active_only=True,
        sort_order="asc",
        offset=5,
        limit=10,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.total == 1

    service.list_monitors.assert_called_once_with(
        user_id=USER_ID,
        active_only=True,
        sort_order="asc",
        offset=5,
        limit=10,
    )


def test_get_monitor_returns_response(api_environment):
    db, service = api_environment
    service.get_monitor.return_value = MONITOR_RESPONSE

    response = route_module.get_research_update_monitor(
        monitor_id=MONITOR_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.id == MONITOR_ID

    service.get_monitor.assert_called_once_with(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
    )


def test_get_monitor_returns_404(api_environment):
    db, service = api_environment
    service.get_monitor.side_effect = LookupError(
        "Research update monitor not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_update_monitor(
            monitor_id=MONITOR_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404


def test_update_monitor_forwards_payload(api_environment):
    db, service = api_environment
    service.update_monitor.return_value = MONITOR_RESPONSE

    response = route_module.update_research_update_monitor(
        monitor_id=MONITOR_ID,
        payload=SimpleNamespace(
            interval_hours=48,
            is_active=False,
        ),
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.id == MONITOR_ID

    service.update_monitor.assert_called_once_with(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
        interval_hours=48,
        is_active=False,
    )


def test_update_monitor_returns_422(api_environment):
    db, service = api_environment
    service.update_monitor.side_effect = ValueError(
        "Invalid monitor update."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.update_research_update_monitor(
            monitor_id=MONITOR_ID,
            payload=SimpleNamespace(
                interval_hours=0,
                is_active=None,
            ),
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 422


def test_delete_monitor_returns_response(api_environment):
    db, service = api_environment
    service.delete_monitor.return_value = DELETE_RESPONSE

    response = route_module.delete_research_update_monitor(
        monitor_id=MONITOR_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.library_item_id == LIBRARY_ITEM_ID

    service.delete_monitor.assert_called_once_with(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
    )


def test_delete_monitor_returns_404(api_environment):
    db, service = api_environment
    service.delete_monitor.side_effect = LookupError(
        "Research update monitor not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.delete_research_update_monitor(
            monitor_id=MONITOR_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404


def test_trigger_check_queues_celery_task(
    api_environment,
    monkeypatch,
):
    db, service = api_environment
    service.get_monitor.return_value = MONITOR_RESPONSE

    fake_task = SimpleNamespace(id="celery-task-123")
    delay = MagicMock(return_value=fake_task)

    monkeypatch.setattr(
        route_module,
        "check_research_update_monitor",
        SimpleNamespace(delay=delay),
    )

    response = route_module.trigger_research_update_check(
        monitor_id=MONITOR_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response["monitor_id"] == MONITOR_ID
    assert response["celery_task_id"] == "celery-task-123"

    delay.assert_called_once_with(str(MONITOR_ID))


def test_trigger_check_rejects_paused_monitor(
    api_environment,
    monkeypatch,
):
    db, service = api_environment
    paused_monitor = MONITOR_RESPONSE.model_copy(
        update={"is_active": False}
    )
    service.get_monitor.return_value = paused_monitor

    delay = MagicMock()

    monkeypatch.setattr(
        route_module,
        "check_research_update_monitor",
        SimpleNamespace(delay=delay),
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.trigger_research_update_check(
            monitor_id=MONITOR_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 409
    delay.assert_not_called()


def test_trigger_check_returns_404(api_environment):
    db, service = api_environment
    service.get_monitor.side_effect = LookupError(
        "Research update monitor not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.trigger_research_update_check(
            monitor_id=MONITOR_ID,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404


def test_list_updates_forwards_filters(api_environment):
    db, service = api_environment
    service.list_updates.return_value = UPDATE_LIST_RESPONSE

    response = route_module.list_research_updates(
        monitor_id=MONITOR_ID,
        query="AI",
        unread_only=True,
        sort_order="asc",
        offset=5,
        limit=10,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.total == 0

    service.list_updates.assert_called_once_with(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
        query="AI",
        unread_only=True,
        sort_order="asc",
        offset=5,
        limit=10,
    )


def test_list_updates_returns_404(api_environment):
    db, service = api_environment
    service.list_updates.side_effect = LookupError(
        "Research update monitor not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.list_research_updates(
            monitor_id=MONITOR_ID,
            query=None,
            unread_only=False,
            sort_order="desc",
            offset=0,
            limit=20,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404


def test_mark_update_read_returns_response(api_environment):
    db, service = api_environment
    service.mark_update_read.return_value = READ_RESPONSE

    response = route_module.mark_research_update_read(
        update_id=UPDATE_ID,
        is_read=True,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.update_id == UPDATE_ID

    service.mark_update_read.assert_called_once_with(
        update_id=UPDATE_ID,
        user_id=USER_ID,
        is_read=True,
    )


def test_mark_update_unread_forwards_false(api_environment):
    db, service = api_environment
    service.mark_update_read.return_value = READ_RESPONSE

    route_module.mark_research_update_read(
        update_id=UPDATE_ID,
        is_read=False,
        current_user=CURRENT_USER,
        db=db,
    )

    assert service.mark_update_read.call_args.kwargs["is_read"] is False


def test_mark_update_returns_404(api_environment):
    db, service = api_environment
    service.mark_update_read.side_effect = LookupError(
        "Research update item not found."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.mark_research_update_read(
            update_id=UPDATE_ID,
            is_read=True,
            current_user=CURRENT_USER,
            db=db,
        )

    assert exc_info.value.status_code == 404
