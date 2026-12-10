
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from app.repositories.research_library_repository import (
    ResearchLibraryRepository,
)


USER_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
NOW = datetime.now(timezone.utc)


def compile_statement(statement):
    return str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"render_postcompile": True},
        )
    )


def test_get_task_for_save_filters_by_task_and_owner():
    db = MagicMock()
    expected_row = (MagicMock(), MagicMock(), MagicMock())

    db.execute.return_value.one_or_none.return_value = expected_row

    repository = ResearchLibraryRepository(db)

    result = repository.get_task_for_save(TASK_ID, USER_ID)

    assert result == expected_row

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "research_tasks.id" in sql
    assert "research_projects.user_id" in sql
    assert "research_results" in sql


def test_get_task_for_save_returns_none_when_not_found():
    db = MagicMock()
    db.execute.return_value.one_or_none.return_value = None

    repository = ResearchLibraryRepository(db)

    result = repository.get_task_for_save(TASK_ID, USER_ID)

    assert result is None


def test_get_item_by_task_filters_by_owner():
    db = MagicMock()
    expected_item = MagicMock()

    db.scalar.return_value = expected_item

    repository = ResearchLibraryRepository(db)

    result = repository.get_item_by_task(TASK_ID, USER_ID)

    assert result is expected_item

    statement = db.scalar.call_args.args[0]
    sql = compile_statement(statement)

    assert "research_library_items.task_id" in sql
    assert "research_library_items.user_id" in sql


def test_create_item_persists_and_refreshes():
    db = MagicMock()

    repository = ResearchLibraryRepository(db)

    item = repository.create_item(
        user_id=USER_ID,
        task_id=TASK_ID,
    )

    assert item.user_id == USER_ID
    assert item.task_id == TASK_ID

    db.add.assert_called_once_with(item)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(item)


def test_list_items_applies_owner_and_filters():
    db = MagicMock()
    db.scalar.return_value = 1
    db.execute.return_value.all.return_value = []

    repository = ResearchLibraryRepository(db)

    date_from = NOW - timedelta(days=7)
    date_to = NOW

    rows, total = repository.list_items(
        USER_ID,
        query="AI",
        project_id=PROJECT_ID,
        mode="deep",
        depth="advanced",
        date_from=date_from,
        date_to=date_to,
        sort_order="asc",
        offset=5,
        limit=10,
    )

    assert rows == []
    assert total == 1

    count_statement = db.scalar.call_args.args[0]
    count_sql = compile_statement(count_statement)

    list_statement = db.execute.call_args.args[0]
    list_sql = compile_statement(list_statement)

    for sql in (count_sql, list_sql):
        assert "research_library_items.user_id" in sql
        assert "research_projects.user_id" in sql
        assert "research_tasks.topic" in sql
        assert "research_projects.title" in sql
        assert "research_tasks.mode" in sql
        assert "research_tasks.depth" in sql
        assert "research_library_items.created_at" in sql

    assert "LIMIT" in list_sql
    assert "OFFSET" in list_sql


def test_list_items_returns_count_and_rows():
    db = MagicMock()

    expected_rows = [
        (MagicMock(), MagicMock(), MagicMock(), MagicMock())
    ]

    db.scalar.return_value = 1
    db.execute.return_value.all.return_value = expected_rows

    repository = ResearchLibraryRepository(db)

    rows, total = repository.list_items(USER_ID)

    assert rows == expected_rows
    assert total == 1


def test_list_items_supports_descending_sort():
    db = MagicMock()
    db.scalar.return_value = 0
    db.execute.return_value.all.return_value = []

    repository = ResearchLibraryRepository(db)

    repository.list_items(
        USER_ID,
        sort_order="desc",
    )

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "research_library_items.created_at DESC" in sql


def test_get_item_detail_filters_by_task_and_owner():
    db = MagicMock()
    expected_row = (MagicMock(), MagicMock(), MagicMock(), MagicMock())

    db.execute.return_value.one_or_none.return_value = expected_row

    repository = ResearchLibraryRepository(db)

    result = repository.get_item_detail(TASK_ID, USER_ID)

    assert result == expected_row

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "research_tasks.id" in sql
    assert "research_library_items.user_id" in sql
    assert "research_projects.user_id" in sql


def test_get_item_detail_returns_none_when_missing():
    db = MagicMock()
    db.execute.return_value.one_or_none.return_value = None

    repository = ResearchLibraryRepository(db)

    result = repository.get_item_detail(TASK_ID, USER_ID)

    assert result is None


def test_delete_item_deletes_and_commits():
    db = MagicMock()
    item = MagicMock()

    repository = ResearchLibraryRepository(db)

    repository.delete_item(item)

    db.delete.assert_called_once_with(item)
    db.commit.assert_called_once()
