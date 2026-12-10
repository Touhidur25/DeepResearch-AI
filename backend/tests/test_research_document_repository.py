
import uuid
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from app.repositories.research_document_repository import (
    ResearchDocumentRepository,
)


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
DOCUMENT_ID = uuid.uuid4()


def compile_statement(statement):
    return str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"render_postcompile": True},
        )
    )


def test_get_owned_project_filters_by_project_and_user():
    db = MagicMock()
    expected_project = MagicMock()

    db.scalar.return_value = expected_project

    repository = ResearchDocumentRepository(db)

    result = repository.get_owned_project(
        PROJECT_ID,
        USER_ID,
    )

    assert result is expected_project

    sql = compile_statement(db.scalar.call_args.args[0])

    assert "research_projects.id" in sql
    assert "research_projects.user_id" in sql


def test_get_owned_project_returns_none_when_not_found():
    db = MagicMock()
    db.scalar.return_value = None

    repository = ResearchDocumentRepository(db)

    result = repository.get_owned_project(
        PROJECT_ID,
        USER_ID,
    )

    assert result is None


def test_get_by_id_filters_by_document_project_and_owner():
    db = MagicMock()
    expected_document = MagicMock()

    db.scalar.return_value = expected_document

    repository = ResearchDocumentRepository(db)

    result = repository.get_by_id(
        DOCUMENT_ID,
        PROJECT_ID,
        USER_ID,
    )

    assert result is expected_document

    sql = compile_statement(db.scalar.call_args.args[0])

    assert "research_documents.id" in sql
    assert "research_documents.project_id" in sql
    assert "research_projects.user_id" in sql


def test_get_by_id_returns_none_when_not_found():
    db = MagicMock()
    db.scalar.return_value = None

    repository = ResearchDocumentRepository(db)

    result = repository.get_by_id(
        DOCUMENT_ID,
        PROJECT_ID,
        USER_ID,
    )

    assert result is None


def test_get_by_hash_filters_by_project_and_sha256():
    db = MagicMock()
    expected_document = MagicMock()

    db.scalar.return_value = expected_document

    repository = ResearchDocumentRepository(db)

    result = repository.get_by_hash(
        PROJECT_ID,
        "a" * 64,
    )

    assert result is expected_document

    sql = compile_statement(db.scalar.call_args.args[0])

    assert "research_documents.project_id" in sql
    assert "research_documents.sha256" in sql


def test_create_document_persists_and_refreshes():
    db = MagicMock()
    repository = ResearchDocumentRepository(db)

    from app.models.research_document import ResearchDocument

    document = ResearchDocument(
        project_id=PROJECT_ID,
        original_filename="research.pdf",
        stored_filename=f"{DOCUMENT_ID}.pdf",
        storage_key=f"{PROJECT_ID}/{DOCUMENT_ID}.pdf",
        file_size=100,
        page_count=1,
        sha256="a" * 64,
    )

    result = repository.create(document)

    assert result is document

    db.add.assert_called_once_with(document)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(document)


def test_create_document_rolls_back_on_error():
    db = MagicMock()
    db.commit.side_effect = RuntimeError("Database failure")

    repository = ResearchDocumentRepository(db)

    from app.models.research_document import ResearchDocument

    document = ResearchDocument(
        project_id=PROJECT_ID,
        original_filename="research.pdf",
        stored_filename=f"{DOCUMENT_ID}.pdf",
        storage_key=f"{PROJECT_ID}/{DOCUMENT_ID}.pdf",
        file_size=100,
        page_count=1,
        sha256="a" * 64,
    )

    try:
        repository.create(document)
        assert False, "Expected database failure."
    except RuntimeError:
        pass

    db.rollback.assert_called_once()


def test_list_by_project_filters_by_owner_and_paginates():
    db = MagicMock()

    expected_documents = [MagicMock()]

    db.scalar.return_value = 1
    db.scalars.return_value.all.return_value = expected_documents

    repository = ResearchDocumentRepository(db)

    documents, total = repository.list_by_project(
        PROJECT_ID,
        USER_ID,
        offset=5,
        limit=10,
    )

    assert documents == expected_documents
    assert total == 1

    count_sql = compile_statement(
        db.scalar.call_args.args[0]
    )

    list_sql = compile_statement(
        db.scalars.call_args.args[0]
    )

    for sql in (count_sql, list_sql):
        assert "research_documents.project_id" in sql
        assert "research_projects.user_id" in sql

    assert "LIMIT" in list_sql
    assert "OFFSET" in list_sql
    assert "research_documents.created_at DESC" in list_sql


def test_list_by_project_returns_empty_result():
    db = MagicMock()

    db.scalar.return_value = 0
    db.scalars.return_value.all.return_value = []

    repository = ResearchDocumentRepository(db)

    documents, total = repository.list_by_project(
        PROJECT_ID,
        USER_ID,
    )

    assert documents == []
    assert total == 0


def test_delete_document_deletes_and_commits():
    db = MagicMock()
    document = MagicMock()

    repository = ResearchDocumentRepository(db)

    repository.delete(document)

    db.delete.assert_called_once_with(document)
    db.commit.assert_called_once()


def test_delete_document_rolls_back_on_error():
    db = MagicMock()
    db.commit.side_effect = RuntimeError("Database failure")

    repository = ResearchDocumentRepository(db)

    try:
        repository.delete(MagicMock())
        assert False, "Expected database failure."
    except RuntimeError:
        pass

    db.rollback.assert_called_once()
