
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.models.research_task_event import ResearchTaskEvent
from app.repositories.research_task_event_repository import (
    ResearchTaskEventRepository,
)


def make_event(
    task_id=None,
    event_id=None,
    created_at=None,
):
    return ResearchTaskEvent(
        id=event_id or uuid.uuid4(),
        task_id=task_id or uuid.uuid4(),
        event_type="progress_updated",
        status="running",
        message="Progress updated.",
        progress=50,
        event_data={"stage": "analysis"},
        created_at=created_at or datetime.now(timezone.utc),
    )


def test_get_by_id_returns_matching_task_event():
    db = MagicMock()
    event = make_event()

    db.scalar.return_value = event

    repository = ResearchTaskEventRepository(db)

    result = repository.get_by_id(
        event_id=event.id,
        task_id=event.task_id,
    )

    assert result is event
    db.scalar.assert_called_once()


def test_get_by_id_returns_none_for_missing_event():
    db = MagicMock()
    db.scalar.return_value = None

    repository = ResearchTaskEventRepository(db)

    result = repository.get_by_id(
        event_id=uuid.uuid4(),
        task_id=uuid.uuid4(),
    )

    assert result is None


def test_get_all_by_task_returns_events_in_repository_order():
    db = MagicMock()
    events = [make_event(), make_event()]

    db.scalars.return_value.all.return_value = events

    repository = ResearchTaskEventRepository(db)

    result = repository.get_all_by_task(
        task_id=events[0].task_id,
        offset=0,
        limit=50,
    )

    assert result == events
    db.scalars.assert_called_once()


def test_get_after_without_cursor_returns_first_events():
    db = MagicMock()
    events = [make_event(), make_event()]

    db.scalars.return_value.all.return_value = events

    repository = ResearchTaskEventRepository(db)

    result = repository.get_after(
        task_id=events[0].task_id,
        cursor=None,
        limit=100,
    )

    assert result == events
    db.scalars.assert_called_once()


def test_get_after_with_cursor_returns_query_results():
    db = MagicMock()

    task_id = uuid.uuid4()
    cursor = make_event(task_id=task_id)
    events = [make_event(task_id=task_id)]

    db.scalars.return_value.all.return_value = events

    repository = ResearchTaskEventRepository(db)

    result = repository.get_after(
        task_id=task_id,
        cursor=cursor,
        limit=100,
    )

    assert result == events
    db.scalars.assert_called_once()


def test_get_after_returns_empty_list_when_no_new_events():
    db = MagicMock()
    db.scalars.return_value.all.return_value = []

    repository = ResearchTaskEventRepository(db)

    result = repository.get_after(
        task_id=uuid.uuid4(),
        cursor=None,
        limit=100,
    )

    assert result == []


def test_add_flushes_event_without_committing():
    db = MagicMock()
    task_id = uuid.uuid4()

    repository = ResearchTaskEventRepository(db)

    result = repository.add(
        task_id=task_id,
        event_type="progress_updated",
        message="Analysis completed.",
        status="running",
        progress=75,
        event_data={"stage": "analysis"},
    )

    assert result.task_id == task_id
    assert result.event_type == "progress_updated"
    assert result.progress == 75

    db.add.assert_called_once_with(result)
    db.flush.assert_called_once()
    db.commit.assert_not_called()
