
import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.api.v1.routes import research_task_events


def make_event(
    event_id: uuid.UUID | None = None,
    event_type: str = "progress_updated",
    status: str = "running",
    progress: int = 35,
) -> dict:
    return {
        "id": str(event_id or uuid.uuid4()),
        "task_id": str(uuid.uuid4()),
        "event_type": event_type,
        "status": status,
        "message": "Research progress updated.",
        "progress": progress,
        "event_data": {"stage": "source_analysis"},
        "created_at": "2026-12-09T10:00:00+00:00",
    }


def make_request(disconnected=False):
    request = MagicMock()
    request.is_disconnected = AsyncMock(return_value=disconnected)
    return request


def test_format_sse_event():
    event = make_event()

    formatted = research_task_events._format_sse_event(event)

    assert f"id: {event['id']}\n" in formatted
    assert "event: progress_updated\n" in formatted
    assert "data: " in formatted
    assert formatted.endswith("\n\n")

    data_line = next(
        line.removeprefix("data: ")
        for line in formatted.splitlines()
        if line.startswith("data: ")
    )

    parsed = json.loads(data_line)

    assert parsed["id"] == event["id"]
    assert parsed["progress"] == 35
    assert parsed["event_data"]["stage"] == "source_analysis"


@pytest.mark.asyncio
async def test_stream_replays_events_and_stops_after_completion(
    monkeypatch,
):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user_id = uuid.uuid4()

    first_event = make_event(progress=35)
    second_event = make_event(
        event_type="status_changed",
        status="completed",
        progress=100,
    )

    batches = [
        ([first_event, second_event], "completed"),
        ([], "completed"),
    ]

    received_cursors = []

    def fake_load_event_batch(
        received_task_id,
        received_project_id,
        received_user_id,
        cursor,
    ):
        received_cursors.append(cursor)

        assert received_task_id == task_id
        assert received_project_id == project_id
        assert received_user_id == user_id

        return batches.pop(0)

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        fake_load_event_batch,
    )
    monkeypatch.setattr(
        research_task_events.asyncio,
        "sleep",
        AsyncMock(),
    )

    stream = research_task_events._research_event_stream(
        request=make_request(),
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        last_event_id=None,
    )

    frames = [frame async for frame in stream]

    assert len(frames) == 2
    assert first_event["id"] in frames[0]
    assert second_event["id"] in frames[1]

    assert received_cursors == [
        None,
        uuid.UUID(second_event["id"]),
    ]


@pytest.mark.asyncio
async def test_stream_resumes_after_last_event_id(monkeypatch):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user_id = uuid.uuid4()

    previous_event_id = uuid.uuid4()
    next_event = make_event(progress=60)

    received_cursors = []

    def fake_load_event_batch(
        received_task_id,
        received_project_id,
        received_user_id,
        cursor,
    ):
        received_cursors.append(cursor)

        if cursor == previous_event_id:
            return [next_event], "completed"

        return [], "completed"

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        fake_load_event_batch,
    )

    stream = research_task_events._research_event_stream(
        request=make_request(),
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        last_event_id=previous_event_id,
    )

    frames = [frame async for frame in stream]

    assert len(frames) == 1
    assert next_event["id"] in frames[0]
    assert received_cursors[0] == previous_event_id


@pytest.mark.asyncio
async def test_stream_stops_when_client_disconnects(monkeypatch):
    request = make_request(disconnected=True)
    load_batch = MagicMock()

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        load_batch,
    )

    stream = research_task_events._research_event_stream(
        request=request,
        project_id=uuid.uuid4(),
        task_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        last_event_id=None,
    )

    frames = [frame async for frame in stream]

    assert frames == []
    load_batch.assert_not_called()


@pytest.mark.asyncio
async def test_stream_sends_heartbeat(monkeypatch):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        lambda *args: ([], "running"),
    )

    monotonic_values = iter([0.0, 16.0])

    monkeypatch.setattr(
        research_task_events,
        "time",
        SimpleNamespace(
            monotonic=lambda: next(monotonic_values),
        ),
    )

    sleep = AsyncMock()

    async def fake_to_thread(function, *args):
        return function(*args)

    monkeypatch.setattr(
        research_task_events,
        "asyncio",
        SimpleNamespace(
            sleep=sleep,
            to_thread=fake_to_thread,
        ),
    )

    request = MagicMock()
    request.is_disconnected = AsyncMock(
        side_effect=[False, True]
    )

    stream = research_task_events._research_event_stream(
        request=request,
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        last_event_id=None,
    )

    frames = [frame async for frame in stream]

    assert frames == [": heartbeat\n\n"]
    sleep.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_fetches_multiple_batches_until_all_events_are_delivered(
    monkeypatch,
):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user_id = uuid.uuid4()

    all_events = [
        make_event(progress=index % 100)
        for index in range(205)
    ]

    batches = [
        all_events[0:100],
        all_events[100:200],
        all_events[200:205],
        [],
    ]

    received_cursors = []

    def fake_load_event_batch(
        received_task_id,
        received_project_id,
        received_user_id,
        cursor,
    ):
        received_cursors.append(cursor)

        events = batches.pop(0)

        if not events:
            return [], "completed"

        return events, (
            "completed"
            if len(events) < research_task_events.SSE_BATCH_SIZE
            else "running"
        )

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        fake_load_event_batch,
    )
    monkeypatch.setattr(
        research_task_events.asyncio,
        "sleep",
        AsyncMock(),
    )

    stream = research_task_events._research_event_stream(
        request=make_request(),
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        last_event_id=None,
    )

    frames = [frame async for frame in stream]

    assert len(frames) == 205

    for index, event in enumerate(all_events):
        assert event["id"] in frames[index]

    assert len(received_cursors) == 4
    assert received_cursors[0] is None
    assert received_cursors[1] == uuid.UUID(
        all_events[99]["id"]
    )
    assert received_cursors[2] == uuid.UUID(
        all_events[199]["id"]
    )
    assert received_cursors[3] == uuid.UUID(
        all_events[204]["id"]
    )


@pytest.mark.asyncio
async def test_stream_handles_exact_batch_boundary(monkeypatch):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user_id = uuid.uuid4()

    events = [
        make_event()
        for _ in range(research_task_events.SSE_BATCH_SIZE)
    ]

    batches = [
        (events, "completed"),
        ([], "completed"),
    ]

    def fake_load_event_batch(*args):
        return batches.pop(0)

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        fake_load_event_batch,
    )
    monkeypatch.setattr(
        research_task_events.asyncio,
        "sleep",
        AsyncMock(),
    )

    stream = research_task_events._research_event_stream(
        request=make_request(),
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        last_event_id=None,
    )

    frames = [frame async for frame in stream]

    assert len(frames) == research_task_events.SSE_BATCH_SIZE


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "terminal_status",
    [
        "completed",
        "failed",
        "cancelled",
    ],
)
async def test_stream_stops_for_every_terminal_status(
    monkeypatch,
    terminal_status,
):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user_id = uuid.uuid4()

    load_batch = MagicMock(
        return_value=([], terminal_status)
    )

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        load_batch,
    )

    stream = research_task_events._research_event_stream(
        request=make_request(),
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        last_event_id=None,
    )

    frames = [frame async for frame in stream]

    assert frames == []
    load_batch.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "terminal_status",
    [
        "completed",
        "failed",
        "cancelled",
    ],
)
async def test_stream_delivers_terminal_event_before_closing(
    monkeypatch,
    terminal_status,
):
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    user_id = uuid.uuid4()

    terminal_event = make_event(
        event_type="status_changed",
        status=terminal_status,
        progress=100 if terminal_status == "completed" else 50,
    )

    batches = [
        ([terminal_event], terminal_status),
        ([], terminal_status),
    ]

    def fake_load_event_batch(*args):
        return batches.pop(0)

    monkeypatch.setattr(
        research_task_events,
        "_load_event_batch",
        fake_load_event_batch,
    )
    monkeypatch.setattr(
        research_task_events.asyncio,
        "sleep",
        AsyncMock(),
    )

    stream = research_task_events._research_event_stream(
        request=make_request(),
        project_id=project_id,
        task_id=task_id,
        user_id=user_id,
        last_event_id=None,
    )

    frames = [frame async for frame in stream]

    assert len(frames) == 1
    assert terminal_event["id"] in frames[0]
    assert terminal_status in frames[0]
