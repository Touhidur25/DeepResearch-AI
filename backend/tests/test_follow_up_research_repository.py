
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, call

import pytest
from sqlalchemy.dialects import postgresql

from app.models.follow_up_research import FollowUpResearch
from app.models.research_task import ResearchTask
from app.repositories.follow_up_research_repository import (
    FollowUpResearchRepository,
)


PROJECT_ID = uuid.uuid4()
OTHER_PROJECT_ID = uuid.uuid4()
ORIGINAL_TASK_ID = uuid.uuid4()
FOLLOW_UP_TASK_ID = uuid.uuid4()


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def repository(db):
    return FollowUpResearchRepository(db)


def test_create_follow_up_creates_task_and_relationship(
    repository,
    db,
):
    follow_up, task = repository.create_follow_up(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        question="Explore unresolved research questions.",
        depth="advanced",
        mode="deep",
        output_language="english",
        max_sources=20,
        additional_instructions="Focus on recent evidence.",
    )

    added_objects = [
        item.args[0]
        for item in db.add.call_args_list
    ]

    assert len(added_objects) == 2

    task = next(
        item
        for item in added_objects
        if isinstance(item, ResearchTask)
    )

    follow_up = next(
        item
        for item in added_objects
        if isinstance(item, FollowUpResearch)
    )

    assert task.project_id == PROJECT_ID
    assert task.topic == "Explore unresolved research questions."
    assert task.depth == "advanced"
    assert task.mode == "deep"
    assert task.output_language == "english"
    assert task.max_sources == 20
    assert task.additional_instructions == (
        "Focus on recent evidence."
    )

    assert follow_up.project_id == PROJECT_ID
    assert follow_up.original_task_id == ORIGINAL_TASK_ID
    assert follow_up.follow_up_task_id == task.id
    assert follow_up.question == (
        "Explore unresolved research questions."
    )

    db.flush.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_has_calls(
        [
            call(follow_up),
            call(task),
        ]
    )


def test_create_follow_up_without_additional_instructions(
    repository,
    db,
):
    repository.create_follow_up(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        question="Investigate another research dimension.",
        depth="intermediate",
        mode="quick",
        output_language="bangla",
        max_sources=10,
    )

    added_objects = [
        item.args[0]
        for item in db.add.call_args_list
    ]

    task = next(
        item
        for item in added_objects
        if isinstance(item, ResearchTask)
    )

    assert task.additional_instructions is None


def test_create_follow_up_flushes_before_creating_relationship(
    repository,
    db,
):
    events = []

    db.add.side_effect = lambda obj: events.append(
        ("add", type(obj))
    )
    db.flush.side_effect = lambda: events.append(("flush", None))
    db.commit.side_effect = lambda: events.append(("commit", None))

    repository.create_follow_up(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        question="Investigate a related research question.",
        depth="beginner",
        mode="quick",
        output_language="english",
        max_sources=5,
    )

    assert events[0] == ("add", ResearchTask)
    assert events[1] == ("flush", None)
    assert events[2] == ("add", FollowUpResearch)
    assert events[3] == ("commit", None)


def test_create_follow_up_rolls_back_on_flush_failure(
    repository,
    db,
):
    db.flush.side_effect = RuntimeError("Flush failed.")

    with pytest.raises(RuntimeError, match="Flush failed"):
        repository.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            question="Investigate a related research question.",
            depth="beginner",
            mode="quick",
            output_language="english",
            max_sources=5,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_create_follow_up_rolls_back_on_commit_failure(
    repository,
    db,
):
    db.commit.side_effect = RuntimeError("Commit failed.")

    with pytest.raises(RuntimeError, match="Commit failed"):
        repository.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            question="Investigate a related research question.",
            depth="beginner",
            mode="quick",
            output_language="english",
            max_sources=5,
        )

    db.rollback.assert_called_once()


def test_create_follow_up_rolls_back_on_refresh_failure(
    repository,
    db,
):
    db.refresh.side_effect = RuntimeError("Refresh failed.")

    with pytest.raises(RuntimeError, match="Refresh failed"):
        repository.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            question="Investigate a related research question.",
            depth="beginner",
            mode="quick",
            output_language="english",
            max_sources=5,
        )

    db.rollback.assert_called_once()


def test_get_by_follow_up_task_returns_matching_record(
    repository,
    db,
):
    expected = SimpleNamespace(
        id=uuid.uuid4(),
        project_id=PROJECT_ID,
        follow_up_task_id=FOLLOW_UP_TASK_ID,
    )

    db.scalar.return_value = expected

    result = repository.get_by_follow_up_task(
        follow_up_task_id=FOLLOW_UP_TASK_ID,
        project_id=PROJECT_ID,
    )

    assert result is expected

    statement = db.scalar.call_args.args[0]

    compiled = statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )

    sql = str(compiled)

    assert "follow_up_task_id" in sql
    assert "project_id" in sql


def test_get_by_follow_up_task_returns_none(
    repository,
    db,
):
    db.scalar.return_value = None

    result = repository.get_by_follow_up_task(
        follow_up_task_id=FOLLOW_UP_TASK_ID,
        project_id=PROJECT_ID,
    )

    assert result is None


def test_get_by_original_task_returns_records(
    repository,
    db,
):
    expected = [
        SimpleNamespace(id=uuid.uuid4()),
        SimpleNamespace(id=uuid.uuid4()),
    ]

    scalars_result = MagicMock()
    scalars_result.all.return_value = expected
    db.scalars.return_value = scalars_result

    result = repository.get_by_original_task(
        original_task_id=ORIGINAL_TASK_ID,
        project_id=PROJECT_ID,
    )

    assert result == expected

    statement = db.scalars.call_args.args[0]

    compiled = statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )

    sql = str(compiled)

    assert "original_task_id" in sql
    assert "project_id" in sql
    assert "created_at DESC" in sql


def test_get_by_original_task_returns_empty_list(
    repository,
    db,
):
    scalars_result = MagicMock()
    scalars_result.all.return_value = []
    db.scalars.return_value = scalars_result

    result = repository.get_by_original_task(
        original_task_id=ORIGINAL_TASK_ID,
        project_id=PROJECT_ID,
    )

    assert result == []


def test_get_all_by_project_applies_pagination(
    repository,
    db,
):
    expected = [
        SimpleNamespace(id=uuid.uuid4()),
        SimpleNamespace(id=uuid.uuid4()),
    ]

    scalars_result = MagicMock()
    scalars_result.all.return_value = expected
    db.scalars.return_value = scalars_result

    result = repository.get_all_by_project(
        project_id=PROJECT_ID,
        offset=10,
        limit=5,
    )

    assert result == expected

    statement = db.scalars.call_args.args[0]

    compiled = statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )

    sql = str(compiled)

    assert "project_id" in sql
    assert "LIMIT 5" in sql
    assert "OFFSET 10" in sql
    assert "created_at DESC" in sql


def test_get_all_by_project_uses_default_pagination(
    repository,
    db,
):
    scalars_result = MagicMock()
    scalars_result.all.return_value = []
    db.scalars.return_value = scalars_result

    result = repository.get_all_by_project(
        project_id=PROJECT_ID,
    )

    assert result == []

    statement = db.scalars.call_args.args[0]

    compiled = statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )

    sql = str(compiled)

    assert "LIMIT 20" in sql
    assert "OFFSET 0" in sql


def test_repository_queries_are_project_scoped(
    repository,
    db,
):
    repository.get_by_follow_up_task(
        follow_up_task_id=FOLLOW_UP_TASK_ID,
        project_id=OTHER_PROJECT_ID,
    )

    statement = db.scalar.call_args.args[0]

    compiled = statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )

    sql = str(compiled)

    assert str(OTHER_PROJECT_ID) in sql
