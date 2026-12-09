
import pytest

from app.services.research_embedding_service import (
    DEFAULT_EMBEDDING_DIMENSION,
    DEFAULT_EMBEDDING_MODEL,
    ResearchEmbeddingService,
)


class FakeEmbeddingModel:
    def __init__(self, dimension=384):
        self.dimension = dimension
        self.received_batches = []

    def embed(self, texts):
        texts = list(texts)
        self.received_batches.append(texts)

        for _ in texts:
            yield [0.1] * self.dimension


def test_embedding_service_generates_vectors():
    model = FakeEmbeddingModel()

    service = ResearchEmbeddingService(
        model=model,
    )

    embeddings = service.embed_texts(
        [
            "Artificial intelligence research",
            "কৃত্রিম বুদ্ধিমত্তা গবেষণা",
        ]
    )

    assert len(embeddings) == 2
    assert len(embeddings[0]) == DEFAULT_EMBEDDING_DIMENSION
    assert len(embeddings[1]) == DEFAULT_EMBEDDING_DIMENSION


def test_embedding_service_uses_batches():
    model = FakeEmbeddingModel()

    service = ResearchEmbeddingService(
        model=model,
        batch_size=2,
    )

    embeddings = service.embed_texts(
        [
            "First text",
            "Second text",
            "Third text",
            "Fourth text",
            "Fifth text",
        ]
    )

    assert len(embeddings) == 5
    assert [len(batch) for batch in model.received_batches] == [
        2,
        2,
        1,
    ]


def test_embedding_service_preserves_input_order():
    model = FakeEmbeddingModel()

    service = ResearchEmbeddingService(
        model=model,
    )

    texts = [
        "First research text",
        "Second research text",
    ]

    service.embed_texts(texts)

    assert model.received_batches[0] == texts


def test_empty_texts_return_empty_embeddings():
    model = FakeEmbeddingModel()

    service = ResearchEmbeddingService(
        model=model,
    )

    assert service.embed_texts([]) == []
    assert service.embed_texts(["", "   "]) == []


def test_invalid_embedding_dimension_raises_error():
    model = FakeEmbeddingModel(dimension=128)

    service = ResearchEmbeddingService(
        model=model,
    )

    with pytest.raises(
        ValueError,
        match="Unexpected embedding dimension",
    ):
        service.embed_texts(["Research text"])


def test_embed_query_generates_single_vector():
    model = FakeEmbeddingModel()

    service = ResearchEmbeddingService(
        model=model,
    )

    embedding = service.embed_query(
        "Artificial intelligence research"
    )

    assert len(embedding) == 384


def test_empty_query_raises_error():
    service = ResearchEmbeddingService(
        model=FakeEmbeddingModel(),
    )

    with pytest.raises(
        ValueError,
        match="Query cannot be empty",
    ):
        service.embed_query("   ")


def test_embedding_configuration():
    service = ResearchEmbeddingService(
        model=FakeEmbeddingModel(),
    )

    assert service.model_name == DEFAULT_EMBEDDING_MODEL
    assert service.expected_dimension == 384


def test_invalid_batch_size_raises_error():
    with pytest.raises(ValueError):
        ResearchEmbeddingService(
            batch_size=0,
        )
