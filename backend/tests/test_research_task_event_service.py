
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.research_task_event_service import (
    ResearchProjectNotFoundError,
    ResearchTaskEventNotFoundError,
    ResearchTaskEventService,
    ResearchTaskNotFoundError,
)


@pytest.fixture
def service():
    instance = ResearchTaskEventService(MagicMock())

    instance.project_repository = MagicMock()
    instance.task_repository = MagicMock()
    instance.event_repository = MagicMock()

    return instance


@pytest.fixture
def identifiers():
    return {
        "project_id": uuid.uuid4(),
        "task_id": uuid.uuid4(),
        "user_id": uuid.uuid4(),
        "event_id": uuid.uuid4(),
    }


def configure_owned_task(service, identifiers, status="running"):
    project = SimpleNamespace(
        id=identifiers["project_id"],
        user_id=identifiers["user_id"],
    )

    task = SimpleNamespace(
        id=identifiers["task_id"],
        project_id=identifiers["project_id"],
        status=status,
    )

    service.project_repository.get_by_id.return_value = project
    service.task_repository.get_by_id.return_value = task

    return task


def test_validate_task_ownership_returns_task(
    service,
    identifiers,
):
    task = configure_owned_task(service, identifiers)

    result = service._validate_task_ownership(
        task_id=identifiers["task_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
    )

    assert result is task


def test_validate_task_ownership_rejects_missing_project(
    service,
    identifiers,
):
    service.project_repository.get_by_id.return_value = None

    with pytest.raises(ResearchProjectNotFoundError):
        service._validate_task_ownership(
            task_id=identifiers["task_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
        )

    service.task_repository.get_by_id.assert_not_called()


def test_validate_task_ownership_rejects_missing_task(
    service,
    identifiers,
):
    service.project_repository.get_by_id.return_value = MagicMock()
    service.task_repository.get_by_id.return_value = None

    with pytest.raises(ResearchTaskNotFoundError):
        service._validate_task_ownership(
            task_id=identifiers["task_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
        )


def test_get_events_validates_ownership(
    service,
    identifiers,
):
    configure_owned_task(service, identifiers)

    events = [MagicMock(), MagicMock()]
    service.event_repository.get_all_by_task.return_value = events

    result = service.get_events(
        task_id=identifiers["task_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        offset=5,
        limit=20,
    )

    assert result == events

    service.event_repository.get_all_by_task.assert_called_once_with(
        task_id=identifiers["task_id"],
        offset=5,
        limit=20,
    )


def test_get_event_returns_matching_event(
    service,
    identifiers,
):
    configure_owned_task(service, identifiers)

    event = MagicMock()
    service.event_repository.get_by_id.return_value = event

    result = service.get_event(
        event_id=identifiers["event_id"],
        task_id=identifiers["task_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
    )

    assert result is event


def test_get_event_raises_when_event_missing(
    service,
    identifiers,
):
    configure_owned_task(service, identifiers)
    service.event_repository.get_by_id.return_value = None

    with pytest.raises(ResearchTaskEventNotFoundError):
        service.get_event(
            event_id=identifiers["event_id"],
            task_id=identifiers["task_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
        )


def test_get_events_after_returns_events_and_task_status(
    service,
    identifiers,
):
    task = configure_owned_task(
        service,
        identifiers,
        status="running",
    )

    events = [MagicMock(), MagicMock()]
    service.event_repository.get_after.return_value = events

    result_events, result_status = service.get_events_after(
        task_id=identifiers["task_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
    )

    assert result_events == events
    assert result_status == task.status

    service.event_repository.get_after.assert_called_once_with(
        task_id=identifiers["task_id"],
        cursor=None,
        limit=100,
    )


def test_get_events_after_uses_last_event_as_cursor(
    service,
    identifiers,
):
    configure_owned_task(service, identifiers)

    cursor = MagicMock()
    service.event_repository.get_by_id.return_value = cursor
    service.event_repository.get_after.return_value = []

    result_events, result_status = service.get_events_after(
        task_id=identifiers["task_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        last_event_id=identifiers["event_id"],
        limit=25,
    )

    assert result_events == []
    assert result_status == "running"

    service.event_repository.get_after.assert_called_once_with(
        task_id=identifiers["task_id"],
        cursor=cursor,
        limit=25,
    )


def test_get_events_after_rejects_cursor_from_another_task(
    service,
    identifiers,
):
    configure_owned_task(service, identifiers)
    service.event_repository.get_by_id.return_value = None

    with pytest.raises(ResearchTaskEventNotFoundError):
        service.get_events_after(
            task_id=identifiers["task_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
            last_event_id=identifiers["event_id"],
        )

    service.event_repository.get_after.assert_not_called()
