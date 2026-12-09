
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.research_indexing_service import (
    ResearchIndexingService,
)


TASK_ID = uuid.uuid4()


class FakeChunkingService:
    def __init__(self, chunks=None):
        self.chunks = chunks or []
        self.received_task_id = None
        self.received_result = None

    def build_chunks(self, task_id, research_result):
        self.received_task_id = task_id
        self.received_result = research_result

        return [
            dict(chunk)
            for chunk in self.chunks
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


class FakeChunkRepository:
    def __init__(self, db):
        self.db = db
        self.deleted_task_ids = []
        self.created_chunks = []
        self.chunk_count = 0

    def delete_by_task(self, task_id):
        self.deleted_task_ids.append(task_id)
        return 0

    def create_many(self, chunks, embedding_model):
        self.created_chunks = chunks
        self.embedding_model = embedding_model
        self.chunk_count = len(chunks)

        return len(chunks)

    def count_by_task(self, task_id):
        return self.chunk_count


@pytest.fixture
def indexing_environment(monkeypatch):
    import app.services.research_indexing_service as service_module

    db = MagicMock()

    chunks = [
        {
            "task_id": str(TASK_ID),
            "source_id": "source-1",
            "chunk_type": "source_content",
            "chunk_index": 0,
            "content": "Artificial intelligence research.",
            "content_hash": "hash-1",
            "chunk_metadata": {},
        },
        {
            "task_id": str(TASK_ID),
            "source_id": "source-1",
            "chunk_type": "verified_finding",
            "chunk_index": 0,
            "content": "Verified research finding.",
            "content_hash": "hash-2",
            "chunk_metadata": {},
        },
    ]

    chunking_service = FakeChunkingService(chunks)

    embedding_service = FakeEmbeddingService(
        embeddings=[
            [0.1] * 384,
            [0.2] * 384,
        ]
    )

    monkeypatch.setattr(
        service_module,
        "ResearchChunkRepository",
        FakeChunkRepository,
    )

    service = ResearchIndexingService(
        db=db,
        chunking_service=chunking_service,
        embedding_service=embedding_service,
    )

    return SimpleNamespace(
        service=service,
        db=db,
        chunking_service=chunking_service,
        embedding_service=embedding_service,
    )


def test_index_research_result_persists_chunks(
    indexing_environment,
):
    environment = indexing_environment

    result = environment.service.index_research_result(
        TASK_ID,
        {
            "source_summaries": [],
            "verified_findings": [],
        },
    )

    assert result["status"] == "completed"
    assert result["chunk_count"] == 2

    assert (
        environment.chunking_service.received_task_id
        == str(TASK_ID)
    )

    assert len(environment.embedding_service.received_texts) == 2

    repository = environment.service.chunk_repository

    assert len(repository.created_chunks) == 2
    assert repository.embedding_model == "test-multilingual-model"

    assert len(repository.created_chunks[0]["embedding"]) == 384

    environment.db.commit.assert_called_once()
    environment.db.rollback.assert_not_called()


def test_indexing_replaces_previous_task_chunks(
    indexing_environment,
):
    environment = indexing_environment

    environment.service.index_research_result(
        TASK_ID,
        {},
    )

    repository = environment.service.chunk_repository

    assert repository.deleted_task_ids == [TASK_ID]


def test_indexing_with_no_chunks_clears_old_index(
    monkeypatch,
):
    import app.services.research_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchChunkRepository",
        FakeChunkRepository,
    )

    service = ResearchIndexingService(
        db=db,
        chunking_service=FakeChunkingService([]),
        embedding_service=FakeEmbeddingService([]),
    )

    result = service.index_research_result(
        TASK_ID,
        {},
    )

    assert result["status"] == "completed"
    assert result["chunk_count"] == 0

    assert service.chunk_repository.deleted_task_ids == [
        TASK_ID
    ]

    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_embedding_failure_rolls_back(
    monkeypatch,
):
    import app.services.research_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchChunkRepository",
        FakeChunkRepository,
    )

    service = ResearchIndexingService(
        db=db,
        chunking_service=FakeChunkingService(
            [
                {
                    "task_id": str(TASK_ID),
                    "source_id": "source-1",
                    "chunk_type": "source_content",
                    "chunk_index": 0,
                    "content": "Research content",
                    "content_hash": "hash",
                    "chunk_metadata": {},
                }
            ]
        ),
        embedding_service=FakeEmbeddingService(
            error=RuntimeError("Embedding failure")
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding failure",
    ):
        service.index_research_result(
            TASK_ID,
            {},
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_embedding_count_mismatch_rolls_back(
    monkeypatch,
):
    import app.services.research_indexing_service as service_module

    db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "ResearchChunkRepository",
        FakeChunkRepository,
    )

    service = ResearchIndexingService(
        db=db,
        chunking_service=FakeChunkingService(
            [
                {
                    "task_id": str(TASK_ID),
                    "source_id": "source-1",
                    "chunk_type": "source_content",
                    "chunk_index": 0,
                    "content": "Research content",
                    "content_hash": "hash",
                    "chunk_metadata": {},
                }
            ]
        ),
        embedding_service=FakeEmbeddingService(
            embeddings=[]
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding count does not match",
    ):
        service.index_research_result(
            TASK_ID,
            {},
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_get_task_chunk_count(indexing_environment):
    environment = indexing_environment

    environment.service.chunk_repository.chunk_count = 5

    result = environment.service.get_task_chunk_count(
        TASK_ID
    )

    assert result == 5
