
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from app.repositories.research_memory_repository import (
    ResearchMemoryRepository,
)


PROJECT_ID = uuid.uuid4()
OTHER_PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()


def compile_statement(statement):
    return str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"render_postcompile": True},
        )
    )


def make_memory(**overrides):
    values = {
        "id": uuid.uuid4(),
        "project_id": PROJECT_ID,
        "task_id": TASK_ID,
        "memory_type": "finding",
        "content": "Verified AI research finding.",
        "content_hash": "content-hash-1",
        "embedding": [0.1] * 384,
        "source_references": [
            {
                "source_id": "source-1",
                "quote": "Original evidence quote.",
            }
        ],
        "confidence": 0.85,
        "memory_metadata": {
            "verification_status": "verified",
        },
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }

    values.update(overrides)

    return SimpleNamespace(**values)


def configure_inserted_ids(db, inserted_ids):
    db.execute.return_value.scalars.return_value.all.return_value = (
        inserted_ids
    )


def test_create_many_returns_inserted_count():
    db = MagicMock()

    configure_inserted_ids(
        db,
        [uuid.uuid4(), uuid.uuid4()],
    )

    repository = ResearchMemoryRepository(db)

    memories = [
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "finding",
            "content": "First memory",
            "content_hash": "hash-1",
            "embedding": [0.1] * 384,
            "confidence": 0.9,
        },
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "context",
            "content": "Second memory",
            "content_hash": "hash-2",
            "embedding": [0.2] * 384,
            "confidence": 1.0,
        },
    ]

    inserted = repository.create_many(
        memories,
        embedding_model="test-model",
    )

    assert inserted == 2
    db.execute.assert_called_once()


def test_create_many_ignores_duplicate_project_content():
    db = MagicMock()

    configure_inserted_ids(
        db,
        [uuid.uuid4()],
    )

    repository = ResearchMemoryRepository(db)

    memories = [
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "finding",
            "content": "Duplicate memory",
            "content_hash": "same-hash",
            "embedding": [0.1] * 384,
        },
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "finding",
            "content": "Duplicate memory",
            "content_hash": "same-hash",
            "embedding": [0.1] * 384,
        },
    ]

    inserted = repository.create_many(
        memories,
        embedding_model="test-model",
    )

    assert inserted == 1

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "ON CONFLICT ON CONSTRAINT" in sql
    assert (
        "uq_research_memories_project_content_hash"
        in sql
    )
    assert "DO NOTHING" in sql
    assert "RETURNING research_memories.id" in sql


def test_create_many_stores_embedding_model_in_metadata():
    db = MagicMock()

    configure_inserted_ids(
        db,
        [uuid.uuid4()],
    )

    repository = ResearchMemoryRepository(db)

    repository.create_many(
        [
            {
                "project_id": str(PROJECT_ID),
                "task_id": str(TASK_ID),
                "memory_type": "finding",
                "content": "Research finding",
                "content_hash": "hash",
                "embedding": [0.1] * 384,
                "memory_metadata": {
                    "verification_status": "verified",
                },
            }
        ],
        embedding_model="test-multilingual-model",
    )

    statement = db.execute.call_args.args[0]

    record = statement.compile(
        dialect=postgresql.dialect()
    ).params

    assert "embedding_model" in str(record)
    assert "test-multilingual-model" in str(record)


def test_create_many_empty_list_skips_database():
    db = MagicMock()

    repository = ResearchMemoryRepository(db)

    result = repository.create_many(
        [],
        embedding_model="test-model",
    )

    assert result == 0
    db.execute.assert_not_called()


def test_create_many_returns_zero_when_all_records_are_duplicates():
    db = MagicMock()

    configure_inserted_ids(db, [])

    repository = ResearchMemoryRepository(db)

    result = repository.create_many(
        [
            {
                "project_id": str(PROJECT_ID),
                "task_id": str(TASK_ID),
                "memory_type": "finding",
                "content": "Existing memory",
                "content_hash": "existing-hash",
                "embedding": [0.1] * 384,
            }
        ],
        embedding_model="test-model",
    )

    assert result == 0


def test_delete_by_task_filters_task_id():
    db = MagicMock()
    db.execute.return_value.rowcount = 3

    repository = ResearchMemoryRepository(db)

    deleted = repository.delete_by_task(TASK_ID)

    assert deleted == 3

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "DELETE FROM research_memories" in sql
    assert "research_memories.task_id" in sql


def test_count_by_project_uses_project_filter():
    db = MagicMock()
    db.scalar.return_value = 7

    repository = ResearchMemoryRepository(db)

    result = repository.count_by_project(PROJECT_ID)

    assert result == 7

    statement = db.scalar.call_args.args[0]
    sql = compile_statement(statement)

    assert "count(*)" in sql.lower()
    assert "research_memories.project_id" in sql


def test_count_by_task_uses_task_filter():
    db = MagicMock()
    db.scalar.return_value = 4

    repository = ResearchMemoryRepository(db)

    result = repository.count_by_task(TASK_ID)

    assert result == 4

    statement = db.scalar.call_args.args[0]
    sql = compile_statement(statement)

    assert "count(*)" in sql.lower()
    assert "research_memories.task_id" in sql


def test_search_similar_filters_by_project():
    db = MagicMock()
    db.execute.return_value.all.return_value = []

    repository = ResearchMemoryRepository(db)

    results = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
    )

    assert results == []

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "research_memories.project_id" in sql

    assert PROJECT_ID in statement.compile(
        dialect=postgresql.dialect()
    ).params.values()


def test_search_similar_filters_by_memory_type():
    db = MagicMock()
    db.execute.return_value.all.return_value = []

    repository = ResearchMemoryRepository(db)

    repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
        memory_type="finding",
    )

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "research_memories.project_id" in sql
    assert "research_memories.memory_type" in sql


def test_search_similar_orders_by_distance_and_limits_results():
    db = MagicMock()
    db.execute.return_value.all.return_value = []

    repository = ResearchMemoryRepository(db)

    repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
        limit=5,
    )

    statement = db.execute.call_args.args[0]
    sql = compile_statement(statement)

    assert "ORDER BY" in sql
    assert "LIMIT" in sql

    assert 5 in statement.compile(
        dialect=postgresql.dialect()
    ).params.values()


def test_search_similar_returns_memory_data():
    db = MagicMock()

    memory = make_memory()

    db.execute.return_value.all.return_value = [
        (memory, 0.15)
    ]

    repository = ResearchMemoryRepository(db)

    results = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
    )

    assert len(results) == 1

    result = results[0]

    assert result["id"] == str(memory.id)
    assert result["project_id"] == str(PROJECT_ID)
    assert result["task_id"] == str(TASK_ID)
    assert result["memory_type"] == "finding"
    assert result["content"] == memory.content
    assert result["content_hash"] == memory.content_hash
    assert result["source_references"] == memory.source_references
    assert result["confidence"] == 0.85
    assert result["metadata"] == memory.memory_metadata


def test_search_similar_calculates_cosine_similarity():
    db = MagicMock()

    memory = make_memory()

    db.execute.return_value.all.return_value = [
        (memory, 0.2)
    ]

    repository = ResearchMemoryRepository(db)

    results = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
    )

    assert results[0]["similarity"] == 0.8


def test_search_similar_clamps_similarity_to_valid_range():
    db = MagicMock()

    memory = make_memory()

    db.execute.return_value.all.return_value = [
        (memory, -0.2)
    ]

    repository = ResearchMemoryRepository(db)

    results = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
    )

    assert results[0]["similarity"] == 1.0


def test_search_similar_returns_empty_for_zero_limit():
    db = MagicMock()

    repository = ResearchMemoryRepository(db)

    result = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
        limit=0,
    )

    assert result == []
    db.execute.assert_not_called()


def test_search_similar_returns_empty_for_negative_limit():
    db = MagicMock()

    repository = ResearchMemoryRepository(db)

    result = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
        limit=-1,
    )

    assert result == []
    db.execute.assert_not_called()


def test_search_similar_returns_empty_for_empty_embedding():
    db = MagicMock()

    repository = ResearchMemoryRepository(db)

    result = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[],
    )

    assert result == []
    db.execute.assert_not_called()


def test_search_similar_supports_different_project_ids():
    db = MagicMock()
    db.execute.return_value.all.return_value = []

    repository = ResearchMemoryRepository(db)

    repository.search_similar(
        project_id=OTHER_PROJECT_ID,
        query_embedding=[0.1] * 384,
    )

    statement = db.execute.call_args.args[0]
    params = statement.compile(
        dialect=postgresql.dialect()
    ).params

    assert OTHER_PROJECT_ID in params.values()
    assert PROJECT_ID not in params.values()


def test_search_similar_returns_empty_metadata_and_references():
    db = MagicMock()

    memory = make_memory(
        source_references=None,
        memory_metadata=None,
    )

    db.execute.return_value.all.return_value = [
        (memory, 0.1)
    ]

    repository = ResearchMemoryRepository(db)

    results = repository.search_similar(
        project_id=PROJECT_ID,
        query_embedding=[0.1] * 384,
    )

    assert results[0]["source_references"] == []
    assert results[0]["metadata"] == {}
