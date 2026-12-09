
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.research_memory_indexing_service import (
    ResearchMemoryIndexingService,
)


PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()


class FakeExtractionService:
    def __init__(self, memories=None, error=None):
        self.memories = memories or []
        self.error = error
        self.received_project_id = None
        self.received_task_id = None
        self.received_result = None
        self.received_topic = None

    def extract_memories(
        self,
        project_id,
        task_id,
        research_result,
        task_topic=None,
    ):
        self.received_project_id = project_id
        self.received_task_id = task_id
        self.received_result = research_result
        self.received_topic = task_topic

        if self.error:
            raise self.error

        return [
            dict(memory)
            for memory in self.memories
        ]


class FakeEmbeddingService:
    model_name = "test-multilingual-model"

    def __init__(self, embeddings=None, error=None):
        self.embeddings = embeddings or []
        self.error = error
        self.received_texts = []

    def embed_texts(self, texts):
        self.received_texts = list(texts)

        if self.error:
            raise self.error

        return self.embeddings


class FakeMemoryRepository:
    def __init__(self, db):
        self.db = db
        self.created_memories = []
        self.embedding_model = None
        self.memory_count = 0
        self.project_count = 0

    def create_many(self, memories, embedding_model):
        self.created_memories = memories
        self.embedding_model = embedding_model

        return len(memories)

    def count_by_project(self, project_id):
        return self.project_count

    def count_by_task(self, task_id):
        return self.memory_count

    def search_similar(
        self,
        project_id,
        query_embedding,
        limit=8,
        memory_type=None,
    ):
        return []


@pytest.fixture
def indexing_environment(monkeypatch):
    import app.services.research_memory_indexing_service as service_module

    db = MagicMock()

    memories = [
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "finding",
            "content": "Verified AI research finding.",
            "content_hash": "hash-1",
            "confidence": 0.85,
            "source_references": [],
            "memory_metadata": {},
        },
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "context",
            "content": "Research topic: Artificial Intelligence",
            "content_hash": "hash-2",
            "confidence": 1.0,
            "source_references": [],
            "memory_metadata": {},
        },
    ]

    extraction_service = FakeExtractionService(memories)

    embedding_service = FakeEmbeddingService(
        embeddings=[
            [0.1] * 384,
            [0.2] * 384,
        ]
    )

    monkeypatch.setattr(
        service_module,
        "ResearchMemoryRepository",
        FakeMemoryRepository,
    )

    service = ResearchMemoryIndexingService(
        db=db,
        extraction_service=extraction_service,
        embedding_service=embedding_service,
    )

    return SimpleNamespace(
        service=service,
        db=db,
        extraction_service=extraction_service,
        embedding_service=embedding_service,
    )


def test_index_research_memory_persists_memories(
    indexing_environment,
):
    environment = indexing_environment

    result = environment.service.index_research_memory(
        PROJECT_ID,
        TASK_ID,
        {
            "verified_findings": [],
        },
        task_topic="Artificial Intelligence",
    )

    assert result["status"] == "completed"
    assert result["memory_count"] == 2
    assert result["inserted_count"] == 2

    assert (
        environment.extraction_service.received_project_id
        == str(PROJECT_ID)
    )

    assert (
        environment.extraction_service.received_task_id
        == str(TASK_ID)
    )

    assert (
        environment.extraction_service.received_topic
        == "Artificial Intelligence"
    )

    assert len(environment.embedding_service.received_texts) == 2

    repository = environment.service.memory_repository

    assert len(repository.created_memories) == 2
    assert repository.embedding_model == "test-multilingual-model"

    assert len(repository.created_memories[0]["embedding"]) == 384

    environment.db.commit.assert_called_once()
    environment.db.rollback.assert_not_called()


def test_indexing_uses_project_and_task_uuid(
    indexing_environment,
):
    environment = indexing_environment

    environment.service.index_research_memory(
        str(PROJECT_ID),
        str(TASK_ID),
        {},
    )

    assert (
        environment.extraction_service.received_project_id
        == str(PROJECT_ID)
    )

    assert (
        environment.extraction_service.received_task_id
        == str(TASK_ID)
    )


def test_no_memories_skips_embedding(
    monkeypatch,
):
    import app.services.research_memory_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchMemoryRepository",
        FakeMemoryRepository,
    )

    embedding_service = FakeEmbeddingService([])

    service = ResearchMemoryIndexingService(
        db=db,
        extraction_service=FakeExtractionService([]),
        embedding_service=embedding_service,
    )

    result = service.index_research_memory(
        PROJECT_ID,
        TASK_ID,
        {},
    )

    assert result["status"] == "completed"
    assert result["memory_count"] == 0
    assert result["inserted_count"] == 0

    assert embedding_service.received_texts == []

    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_embedding_failure_rolls_back(
    monkeypatch,
):
    import app.services.research_memory_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchMemoryRepository",
        FakeMemoryRepository,
    )

    memories = [
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "finding",
            "content": "Research content",
            "content_hash": "hash",
            "confidence": 0.8,
        }
    ]

    service = ResearchMemoryIndexingService(
        db=db,
        extraction_service=FakeExtractionService(memories),
        embedding_service=FakeEmbeddingService(
            error=RuntimeError("Embedding failure")
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding failure",
    ):
        service.index_research_memory(
            PROJECT_ID,
            TASK_ID,
            {},
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_embedding_count_mismatch_rolls_back(
    monkeypatch,
):
    import app.services.research_memory_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchMemoryRepository",
        FakeMemoryRepository,
    )

    memories = [
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "finding",
            "content": "First research memory",
            "content_hash": "hash-1",
        },
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "context",
            "content": "Second research memory",
            "content_hash": "hash-2",
        },
    ]

    service = ResearchMemoryIndexingService(
        db=db,
        extraction_service=FakeExtractionService(memories),
        embedding_service=FakeEmbeddingService(
            embeddings=[[0.1] * 384]
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding count does not match",
    ):
        service.index_research_memory(
            PROJECT_ID,
            TASK_ID,
            {},
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_invalid_embedding_dimension_rolls_back(
    monkeypatch,
):
    import app.services.research_memory_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchMemoryRepository",
        FakeMemoryRepository,
    )

    memories = [
        {
            "project_id": str(PROJECT_ID),
            "task_id": str(TASK_ID),
            "memory_type": "finding",
            "content": "Research memory",
            "content_hash": "hash",
        }
    ]

    service = ResearchMemoryIndexingService(
        db=db,
        extraction_service=FakeExtractionService(memories),
        embedding_service=FakeEmbeddingService(
            embeddings=[[0.1] * 128]
        ),
    )

    with pytest.raises(
        ValueError,
        match="384 dimensions",
    ):
        service.index_research_memory(
            PROJECT_ID,
            TASK_ID,
            {},
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_extraction_failure_rolls_back(
    monkeypatch,
):
    import app.services.research_memory_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchMemoryRepository",
        FakeMemoryRepository,
    )

    service = ResearchMemoryIndexingService(
        db=db,
        extraction_service=FakeExtractionService(
            error=RuntimeError("Extraction failure")
        ),
        embedding_service=FakeEmbeddingService([]),
    )

    with pytest.raises(
        RuntimeError,
        match="Extraction failure",
    ):
        service.index_research_memory(
            PROJECT_ID,
            TASK_ID,
            {},
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_project_memory_count(indexing_environment):
    environment = indexing_environment

    environment.service.memory_repository.project_count = 7

    result = environment.service.get_project_memory_count(
        PROJECT_ID
    )

    assert result == 7
