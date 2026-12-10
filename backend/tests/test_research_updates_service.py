
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.schemas.research_updates import (
    ResearchUpdateItemResponse,
    ResearchUpdateMonitorResponse,
)
from app.services import research_updates_service as service_module


USER_ID = uuid.uuid4()
LIBRARY_ITEM_ID = uuid.uuid4()
MONITOR_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
UPDATE_ID = uuid.uuid4()
NOW = datetime.now(timezone.utc)


def make_monitor():
    return SimpleNamespace(
        id=MONITOR_ID,
        library_item_id=LIBRARY_ITEM_ID,
        interval_hours=24,
        is_active=True,
        last_checked_at=None,
        next_check_at=NOW + timedelta(hours=24),
        created_at=NOW,
        updated_at=NOW,
    )


def make_monitor_row(monitor=None):
    return (
        monitor or make_monitor(),
        SimpleNamespace(id=LIBRARY_ITEM_ID),
        SimpleNamespace(id=TASK_ID, topic="Artificial Intelligence"),
        SimpleNamespace(id=PROJECT_ID, title="AI Research Project"),
    )


def make_update():
    return SimpleNamespace(
        id=UPDATE_ID,
        monitor_id=MONITOR_ID,
        title="New AI Research",
        url="https://example.com/research",
        content="New research content.",
        score=0.95,
        published_date="2026-12-10",
        is_read=False,
        detected_at=NOW,
    )


class FakeRepository:
    def __init__(self):
        self.library_row = (object(), object(), object())
        self.monitor_row = make_monitor_row()
        self.monitor = self.monitor_row[0]
        self.update_item = make_update()
        self.rows = [self.monitor_row]
        self.updates = [self.update_item]
        self.total = 1
        self.created_arguments = None
        self.updated_arguments = None
        self.deleted_monitor = None
        self.marked_update = None

    def get_library_item(self, **kwargs):
        return self.library_row

    def get_monitor_by_library_item(self, **kwargs):
        return None

    def create_monitor(self, **kwargs):
        self.created_arguments = kwargs
        return self.monitor

    def get_monitor(self, **kwargs):
        return self.monitor_row

    def list_monitors(self, **kwargs):
        return self.rows, self.total

    def update_monitor(self, monitor, **kwargs):
        self.updated_arguments = kwargs
        return monitor

    def delete_monitor(self, monitor):
        self.deleted_monitor = monitor

    def list_updates(self, **kwargs):
        return self.updates, self.total

    def get_update_for_user(self, **kwargs):
        return self.update_item

    def mark_update_read(self, item, **kwargs):
        self.marked_update = kwargs
        item.is_read = kwargs["is_read"]
        return item


@pytest.fixture
def service_environment(monkeypatch):
    repository = FakeRepository()

    class FakeRepositoryFactory:
        def __init__(self, db):
            self.repository = repository

        def __getattr__(self, name):
            return getattr(repository, name)

    monkeypatch.setattr(
        service_module,
        "ResearchUpdatesRepository",
        FakeRepositoryFactory,
    )

    service = service_module.ResearchUpdatesService(object())

    return SimpleNamespace(
        service=service,
        repository=repository,
    )


def test_create_monitor_returns_monitor_response(service_environment):
    env = service_environment

    response = env.service.create_monitor(
        library_item_id=LIBRARY_ITEM_ID,
        user_id=USER_ID,
        interval_hours=12,
    )

    assert isinstance(response, ResearchUpdateMonitorResponse)
    assert response.id == MONITOR_ID
    assert response.library_item_id == LIBRARY_ITEM_ID
    assert response.task_id == TASK_ID
    assert response.project_id == PROJECT_ID
    assert response.topic == "Artificial Intelligence"
    assert response.interval_hours == 24

    assert env.repository.created_arguments == {
        "library_item_id": LIBRARY_ITEM_ID,
        "interval_hours": 12,
    }


def test_create_monitor_rejects_missing_library_item(
    service_environment,
):
    env = service_environment
    env.repository.library_row = None

    with pytest.raises(LookupError, match="Saved research was not found"):
        env.service.create_monitor(
            library_item_id=LIBRARY_ITEM_ID,
            user_id=USER_ID,
        )


def test_create_monitor_rejects_duplicate(service_environment):
    env = service_environment
    env.repository.get_monitor_by_library_item = lambda **kwargs: (
        make_monitor()
    )

    with pytest.raises(ValueError, match="already exists"):
        env.service.create_monitor(
            library_item_id=LIBRARY_ITEM_ID,
            user_id=USER_ID,
        )


def test_list_monitors_returns_paginated_response(service_environment):
    env = service_environment

    response = env.service.list_monitors(
        user_id=USER_ID,
        active_only=True,
        offset=0,
        limit=20,
        sort_order="desc",
    )

    assert response.total == 1
    assert response.offset == 0
    assert response.limit == 20
    assert response.has_more is False
    assert len(response.items) == 1
    assert response.items[0].id == MONITOR_ID


def test_list_monitors_calculates_has_more(service_environment):
    env = service_environment
    env.repository.total = 5
    env.repository.rows = [
        make_monitor_row(),
        make_monitor_row(),
    ]

    response = env.service.list_monitors(
        user_id=USER_ID,
        offset=0,
        limit=2,
    )

    assert response.total == 5
    assert response.has_more is True
    assert len(response.items) == 2


def test_get_monitor_returns_monitor(service_environment):
    env = service_environment

    response = env.service.get_monitor(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
    )

    assert response.id == MONITOR_ID
    assert response.topic == "Artificial Intelligence"


def test_get_monitor_raises_when_missing(service_environment):
    env = service_environment
    env.repository.get_monitor = lambda **kwargs: None

    with pytest.raises(LookupError, match="monitor not found"):
        env.service.get_monitor(
            monitor_id=MONITOR_ID,
            user_id=USER_ID,
        )


def test_update_monitor_forwards_changes(service_environment):
    env = service_environment

    response = env.service.update_monitor(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
        interval_hours=48,
        is_active=False,
    )

    assert response.id == MONITOR_ID
    assert env.repository.updated_arguments == {
        "interval_hours": 48,
        "is_active": False,
    }


def test_delete_monitor_returns_library_item_id(service_environment):
    env = service_environment

    response = env.service.delete_monitor(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
    )

    assert response.library_item_id == LIBRARY_ITEM_ID
    assert "successfully" in response.message
    assert env.repository.deleted_monitor is env.repository.monitor


def test_delete_monitor_raises_when_missing(service_environment):
    env = service_environment
    env.repository.get_monitor = lambda **kwargs: None

    with pytest.raises(LookupError):
        env.service.delete_monitor(
            monitor_id=MONITOR_ID,
            user_id=USER_ID,
        )


def test_list_updates_returns_update_items(service_environment):
    env = service_environment

    response = env.service.list_updates(
        monitor_id=MONITOR_ID,
        user_id=USER_ID,
        unread_only=True,
        query="AI",
        offset=0,
        limit=10,
    )

    assert response.total == 1
    assert len(response.items) == 1
    assert isinstance(response.items[0], ResearchUpdateItemResponse)
    assert response.items[0].id == UPDATE_ID
    assert response.items[0].is_read is False


def test_list_updates_rejects_missing_monitor(service_environment):
    env = service_environment
    env.repository.get_monitor = lambda **kwargs: None

    with pytest.raises(LookupError, match="monitor not found"):
        env.service.list_updates(
            monitor_id=MONITOR_ID,
            user_id=USER_ID,
        )


def test_mark_update_as_read(service_environment):
    env = service_environment

    response = env.service.mark_update_read(
        update_id=UPDATE_ID,
        user_id=USER_ID,
        is_read=True,
    )

    assert response.update_id == UPDATE_ID
    assert "marked as read" in response.message
    assert env.repository.marked_update == {"is_read": True}


def test_mark_update_as_unread(service_environment):
    env = service_environment

    response = env.service.mark_update_read(
        update_id=UPDATE_ID,
        user_id=USER_ID,
        is_read=False,
    )

    assert response.update_id == UPDATE_ID
    assert "marked as unread" in response.message
    assert env.repository.marked_update == {"is_read": False}


def test_mark_update_rejects_item_not_owned(service_environment):
    env = service_environment
    env.repository.get_update_for_user = lambda **kwargs: None

    with pytest.raises(LookupError, match="item not found"):
        env.service.mark_update_read(
            update_id=UPDATE_ID,
            user_id=USER_ID,
        )
