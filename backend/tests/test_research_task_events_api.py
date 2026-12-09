
import uuid
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes import research_task_events
from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.services.research_task_event_service import (
    ResearchProjectNotFoundError,
    ResearchTaskEventNotFoundError,
    ResearchTaskNotFoundError,
)


@pytest.fixture
def identifiers():
    return {
        "project_id": uuid.uuid4(),
        "task_id": uuid.uuid4(),
        "user_id": uuid.uuid4(),
        "event_id": uuid.uuid4(),
    }


@pytest.fixture
def api_client(monkeypatch, identifiers):
    app = FastAPI()
    app.include_router(
        research_task_events.router,
        prefix="/api/v1",
    )

    current_user = MagicMock(spec=User)
    current_user.id = identifiers["user_id"]
    current_user.is_active = True

    app.dependency_overrides[get_current_active_user] = (
        lambda: current_user
    )

    app.dependency_overrides[get_db] = lambda: MagicMock()

    monkeypatch.setattr(
        research_task_events,
        "SessionLocal",
        MagicMock,
    )

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


def event_url(identifiers):
    return (
        f"/api/v1/research-projects/{identifiers['project_id']}"
        f"/tasks/{identifiers['task_id']}/events"
    )


def test_get_events_api_returns_events(
    api_client,
    monkeypatch,
    identifiers,
):
    events = [
        {
            "id": str(uuid.uuid4()),
            "task_id": str(identifiers["task_id"]),
            "event_type": "progress_updated",
            "status": "running",
            "message": "Progress updated.",
            "progress": 50,
            "event_data": {},
            "created_at": "2026-12-09T10:00:00+00:00",
        }
    ]

    service = MagicMock()
    service.get_events.return_value = events

    monkeypatch.setattr(
        research_task_events,
        "ResearchTaskEventService",
        lambda db: service,
    )

    response = api_client.get(event_url(identifiers))

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["progress"] == 50


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (ResearchProjectNotFoundError("Project not found."), 404),
        (ResearchTaskNotFoundError("Task not found."), 404),
    ],
)
def test_get_events_api_handles_ownership_errors(
    api_client,
    monkeypatch,
    identifiers,
    error,
    expected_status,
):
    service = MagicMock()
    service.get_events.side_effect = error

    monkeypatch.setattr(
        research_task_events,
        "ResearchTaskEventService",
        lambda db: service,
    )

    response = api_client.get(event_url(identifiers))

    assert response.status_code == expected_status


def test_get_single_event_api_returns_event(
    api_client,
    monkeypatch,
    identifiers,
):
    event = {
        "id": str(identifiers["event_id"]),
        "task_id": str(identifiers["task_id"]),
        "event_type": "progress_updated",
        "status": "running",
        "message": "Progress updated.",
        "progress": 50,
        "event_data": {},
        "created_at": "2026-12-09T10:00:00+00:00",
    }

    service = MagicMock()
    service.get_event.return_value = event

    monkeypatch.setattr(
        research_task_events,
        "ResearchTaskEventService",
        lambda db: service,
    )

    response = api_client.get(
        f"{event_url(identifiers)}/{identifiers['event_id']}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(identifiers["event_id"])


def test_get_single_event_api_returns_404_for_missing_event(
    api_client,
    monkeypatch,
    identifiers,
):
    service = MagicMock()
    service.get_event.side_effect = ResearchTaskEventNotFoundError(
        "Event not found."
    )

    monkeypatch.setattr(
        research_task_events,
        "ResearchTaskEventService",
        lambda db: service,
    )

    response = api_client.get(
        f"{event_url(identifiers)}/{identifiers['event_id']}"
    )

    assert response.status_code == 404


def test_sse_api_returns_streaming_response(
    api_client,
    monkeypatch,
    identifiers,
):
    service = MagicMock()
    service.get_events_after.return_value = ([], "running")

    monkeypatch.setattr(
        research_task_events,
        "ResearchTaskEventService",
        lambda db: service,
    )

    async def fake_event_stream(**kwargs):
        yield ": test heartbeat\n\n"

    monkeypatch.setattr(
        research_task_events,
        "_research_event_stream",
        fake_event_stream,
    )

    with api_client.stream(
        "GET",
        f"{event_url(identifiers)}/stream",
        headers={"Accept": "text/event-stream"},
    ) as response:
        assert response.status_code == 200

        assert response.headers["content-type"].startswith(
            "text/event-stream"
        )
        assert response.headers["cache-control"] == "no-cache"
        assert response.headers["x-accel-buffering"] == "no"

        body = "".join(response.iter_text())

        assert ": test heartbeat\n\n" in body

    service.get_events_after.assert_called_once()


def test_sse_api_rejects_cursor_from_another_task(
    api_client,
    monkeypatch,
    identifiers,
):
    service = MagicMock()
    service.get_events_after.side_effect = (
        ResearchTaskEventNotFoundError(
            "Last-Event-ID does not belong to this research task."
        )
    )

    monkeypatch.setattr(
        research_task_events,
        "ResearchTaskEventService",
        lambda db: service,
    )

    response = api_client.get(
        f"{event_url(identifiers)}/stream",
        headers={
            "Last-Event-ID": str(identifiers["event_id"]),
        },
    )

    assert response.status_code == 404


def test_sse_api_rejects_invalid_last_event_id(
    api_client,
    identifiers,
):
    response = api_client.get(
        f"{event_url(identifiers)}/stream",
        headers={
            "Last-Event-ID": "not-a-valid-uuid",
        },
    )

    assert response.status_code == 422
