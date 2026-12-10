
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.models.research_update_item import ResearchUpdateItem
from app.models.research_update_monitor import ResearchUpdateMonitor
from app.workers import research_update_tasks


NOW = datetime.now(timezone.utc)


class FakeResult:
    def __init__(self, row=None, rowcount=1):
        self.row = row
        self.rowcount = rowcount

    def one_or_none(self):
        return self.row


class FakeScalarResult:
    def __init__(self, items=None):
        self.items = items or []

    def all(self):
        return self.items


class FakeDatabase:
    def __init__(self, row=None, monitors=None):
        self.row = row
        self.monitors = monitors or []
        self.closed = False
        self.rollback_called = False
        self.commit_called = False
        self.executed_statements = []

    def execute(self, statement):
        self.executed_statements.append(statement)

        if isinstance(statement, type(None)):
            return FakeResult()

        if getattr(statement, "is_insert", False):
            return FakeResult(rowcount=1)

        return FakeResult(row=self.row)

    def scalars(self, statement):
        return FakeScalarResult(self.monitors)

    def commit(self):
        self.commit_called = True

    def rollback(self):
        self.rollback_called = True

    def close(self):
        self.closed = True


def make_worker_environment(monkeypatch, active=True):
    monitor_id = uuid.uuid4()
    library_item_id = uuid.uuid4()
    task_id = uuid.uuid4()
    project_id = uuid.uuid4()

    monitor = SimpleNamespace(
        id=monitor_id,
        library_item_id=library_item_id,
        interval_hours=24,
        is_active=active,
        last_checked_at=None,
        next_check_at=NOW + timedelta(hours=24),
    )

    library_item = SimpleNamespace(id=library_item_id)
    task = SimpleNamespace(
        id=task_id,
        topic="Artificial Intelligence",
    )
    project = SimpleNamespace(
        id=project_id,
        title="AI Research Project",
    )

    db = FakeDatabase(
        row=(monitor, library_item, task, project)
    )

    search = MagicMock(
        return_value=[
            {
                "title": "New AI Study",
                "url": "https://example.com/new-study",
                "content": "Research content.",
                "score": 0.95,
                "published_date": "2026-12-10",
            },
            {
                "title": "Another AI Study",
                "url": "https://example.com/another-study",
                "content": "Another research article.",
                "score": 0.90,
                "published_date": None,
            },
            {
                "title": "Invalid result without URL",
                "content": "This result should be ignored.",
            },
        ]
    )

    monkeypatch.setattr(
        research_update_tasks,
        "SessionLocal",
        lambda: db,
    )
    monkeypatch.setattr(
        research_update_tasks,
        "search_tavily",
        search,
    )

    return SimpleNamespace(
        monitor_id=monitor_id,
        monitor=monitor,
        task=task,
        db=db,
        search=search,
    )


def test_update_worker_saves_new_results(monkeypatch):
    env = make_worker_environment(monkeypatch)

    result = research_update_tasks.check_research_update_monitor.run(
        str(env.monitor_id)
    )

    assert result["status"] == "completed"
    assert result["results_found"] == 3
    assert result["new_updates"] == 2

    env.search.assert_called_once_with(
        query="Artificial Intelligence latest developments new research",
        max_results=10,
        search_depth="basic",
    )

    assert env.db.commit_called is True
    assert env.db.rollback_called is False
    assert env.db.closed is True

    assert env.monitor.last_checked_at is not None
    assert env.monitor.next_check_at > env.monitor.last_checked_at

    assert len(env.db.executed_statements) == 3


def test_update_worker_skips_missing_monitor(monkeypatch):
    env = make_worker_environment(monkeypatch)
    env.db.row = None

    result = research_update_tasks.check_research_update_monitor.run(
        str(env.monitor_id)
    )

    assert result["status"] == "skipped"
    assert result["monitor_id"] == str(env.monitor_id)
    assert env.search.called is False
    assert env.db.commit_called is False
    assert env.db.closed is True


def test_update_worker_rejects_invalid_monitor_id(monkeypatch):
    db = FakeDatabase()

    monkeypatch.setattr(
        research_update_tasks,
        "SessionLocal",
        lambda: db,
    )

    with pytest.raises(ValueError):
        research_update_tasks.check_research_update_monitor.run(
            "invalid-uuid"
        )

    assert db.rollback_called is True
    assert db.closed is True


def test_update_worker_rolls_back_when_tavily_fails(monkeypatch):
    env = make_worker_environment(monkeypatch)

    env.search.side_effect = RuntimeError(
        "Simulated Tavily failure."
    )

    with pytest.raises(RuntimeError, match="Tavily failure"):
        research_update_tasks.check_research_update_monitor.run(
            str(env.monitor_id)
        )

    assert env.db.rollback_called is True
    assert env.db.closed is True
    assert env.monitor.last_checked_at is None


def test_dispatcher_enqueues_due_monitors(monkeypatch):
    monitor_one = SimpleNamespace(
        id=uuid.uuid4(),
        interval_hours=24,
        next_check_at=NOW,
    )
    monitor_two = SimpleNamespace(
        id=uuid.uuid4(),
        interval_hours=12,
        next_check_at=NOW,
    )

    db = FakeDatabase(
        monitors=[monitor_one, monitor_two]
    )

    monkeypatch.setattr(
        research_update_tasks,
        "SessionLocal",
        lambda: db,
    )

    delay = MagicMock()

    monkeypatch.setattr(
        research_update_tasks.check_research_update_monitor,
        "delay",
        delay,
    )

    result = (
        research_update_tasks
        .dispatch_due_research_update_monitors.run()
    )

    assert result == {
        "status": "completed",
        "dispatched": 2,
    }

    assert db.commit_called is True
    assert db.closed is True

    assert monitor_one.next_check_at > NOW
    assert monitor_two.next_check_at > NOW

    assert delay.call_count == 2


def test_dispatcher_handles_no_due_monitors(monkeypatch):
    db = FakeDatabase(monitors=[])

    monkeypatch.setattr(
        research_update_tasks,
        "SessionLocal",
        lambda: db,
    )

    delay = MagicMock()

    monkeypatch.setattr(
        research_update_tasks.check_research_update_monitor,
        "delay",
        delay,
    )

    result = (
        research_update_tasks
        .dispatch_due_research_update_monitors.run()
    )

    assert result["dispatched"] == 0
    assert db.commit_called is True
    assert db.closed is True
    delay.assert_not_called()


def test_dispatcher_rolls_back_on_database_error(monkeypatch):
    db = FakeDatabase()

    def failing_scalars(statement):
        raise RuntimeError("Database query failed.")

    db.scalars = failing_scalars

    monkeypatch.setattr(
        research_update_tasks,
        "SessionLocal",
        lambda: db,
    )

    with pytest.raises(RuntimeError, match="Database query failed"):
        (
            research_update_tasks
            .dispatch_due_research_update_monitors.run()
        )

    assert db.rollback_called is True
    assert db.closed is True
