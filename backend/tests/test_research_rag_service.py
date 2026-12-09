
import uuid
from unittest.mock import MagicMock

import pytest

import app.services.research_rag_service as rag_module
from app.services.research_rag_service import (
    ResearchRAGIndexNotReadyError,
    ResearchRAGService,
)


TASK_ID = uuid.uuid4()
CHUNK_ID = str(uuid.uuid4())

CHUNK = {
    "id": CHUNK_ID,
    "task_id": TASK_ID,
    "source_id": "source-1",
    "chunk_type": "source_content",
    "chunk_index": 0,
    "content": (
        "Artificial intelligence can improve research "
        "efficiency by automating repetitive analysis tasks."
    ),
    "metadata": {
        "title": "AI Research Study",
        "url": "https://example.com/research",
    },
    "similarity": 0.85,
}


class FakeEmbeddingService:
    def __init__(self):
        self.received_question = None

    def embed_query(self, question):
        self.received_question = question
        return [0.1] * 384


class FakeChunkRepository:
    def __init__(self, chunks=None):
        self.chunks = chunks or []
        self.received_task_id = None
        self.received_embedding = None
        self.received_limit = None

    def search_similar(
        self,
        task_id,
        query_embedding,
        limit,
    ):
        self.received_task_id = task_id
        self.received_embedding = query_embedding
        self.received_limit = limit
        return self.chunks


class FakeChain:
    def __init__(self, result):
        self.result = result
        self.received_input = None

    def invoke(self, payload):
        self.received_input = payload
        return self.result


class FakePrompt:
    def __init__(self, chain):
        self.chain = chain

    def __or__(self, other):
        return self.chain


@pytest.fixture
def dependencies():
    embedding_service = FakeEmbeddingService()
    repository = FakeChunkRepository([CHUNK])

    service = ResearchRAGService(
        db=MagicMock(),
        embedding_service=embedding_service,
        chunk_repository=repository,
    )

    return service, embedding_service, repository


def test_ask_returns_evidence_grounded_answer(
    dependencies,
    monkeypatch,
):
    service, embedding_service, repository = dependencies

    quote = (
        "Artificial intelligence can improve research "
        "efficiency by automating repetitive analysis tasks."
    )

    chain = FakeChain(
        {
            "answer": (
                "AI can improve research efficiency through "
                "automation."
            ),
            "sufficient_evidence": True,
            "citations": [
                {
                    "chunk_id": CHUNK_ID,
                    "quote": quote,
                }
            ],
            "limitations": ["Evidence is limited to the indexed study."],
        }
    )

    monkeypatch.setattr(
        rag_module,
        "RESEARCH_RAG_ANSWER_PROMPT",
        FakePrompt(chain),
    )

    monkeypatch.setattr(
        service,
        "_get_llm",
        lambda: MagicMock(
            with_structured_output=lambda *args, **kwargs: MagicMock()
        ),
    )

    result = service.ask(
        task_id=TASK_ID,
        question="How can AI improve research?",
        top_k=5,
        topic="AI in research",
        output_language="english",
    )

    assert result.sufficient_evidence is True
    assert result.answer.startswith("AI can improve")
    assert len(result.citations) == 1
    assert result.citations[0].chunk_id == CHUNK_ID
    assert result.citations[0].source_id == "source-1"
    assert result.citations[0].title == "AI Research Study"
    assert result.citations[0].url == "https://example.com/research"
    assert result.retrieved_chunk_count == 1

    assert embedding_service.received_question == (
        "How can AI improve research?"
    )
    assert repository.received_task_id == TASK_ID
    assert repository.received_limit == 5


def test_ask_raises_when_index_is_not_ready(dependencies):
    service, _, repository = dependencies
    repository.chunks = []

    with pytest.raises(ResearchRAGIndexNotReadyError):
        service.ask(
            task_id=TASK_ID,
            question="What does the research say?",
            topic="Research topic",
            output_language="english",
        )


def test_ask_returns_insufficient_response_for_irrelevant_chunks(
    dependencies,
    monkeypatch,
):
    service, _, repository = dependencies

    repository.chunks = [
        {
            **CHUNK,
            "similarity": 0.10,
        }
    ]

    monkeypatch.setattr(
        service,
        "_get_llm",
        lambda: pytest.fail("LLM should not be called."),
    )

    result = service.ask(
        task_id=TASK_ID,
        question="What does the research say?",
        topic="Research topic",
        output_language="english",
    )

    assert result.sufficient_evidence is False
    assert result.citations == []
    assert result.retrieved_chunk_count == 1


def test_ask_rejects_invalid_citation_quote(
    dependencies,
    monkeypatch,
):
    service, _, _ = dependencies

    chain = FakeChain(
        {
            "answer": "AI improves research efficiency.",
            "sufficient_evidence": True,
            "citations": [
                {
                    "chunk_id": CHUNK_ID,
                    "quote": "This quotation does not exist in the source.",
                }
            ],
            "limitations": [],
        }
    )

    monkeypatch.setattr(
        rag_module,
        "RESEARCH_RAG_ANSWER_PROMPT",
        FakePrompt(chain),
    )

    monkeypatch.setattr(
        service,
        "_get_llm",
        lambda: MagicMock(
            with_structured_output=lambda *args, **kwargs: MagicMock()
        ),
    )

    result = service.ask(
        task_id=TASK_ID,
        question="How can AI improve research?",
        topic="AI in research",
        output_language="english",
    )

    assert result.sufficient_evidence is False
    assert result.citations == []
    assert "validated source quotations" in result.answer


def test_ask_rejects_unknown_chunk_citation(
    dependencies,
    monkeypatch,
):
    service, _, _ = dependencies

    chain = FakeChain(
        {
            "answer": "AI improves research efficiency.",
            "sufficient_evidence": True,
            "citations": [
                {
                    "chunk_id": str(uuid.uuid4()),
                    "quote": (
                        "Artificial intelligence can improve research "
                        "efficiency by automating repetitive analysis tasks."
                    ),
                }
            ],
            "limitations": [],
        }
    )

    monkeypatch.setattr(
        rag_module,
        "RESEARCH_RAG_ANSWER_PROMPT",
        FakePrompt(chain),
    )

    monkeypatch.setattr(
        service,
        "_get_llm",
        lambda: MagicMock(
            with_structured_output=lambda *args, **kwargs: MagicMock()
        ),
    )

    result = service.ask(
        task_id=TASK_ID,
        question="How can AI improve research?",
        topic="AI in research",
        output_language="english",
    )

    assert result.sufficient_evidence is False
    assert result.citations == []


def test_ask_returns_insufficient_when_model_rejects_evidence(
    dependencies,
    monkeypatch,
):
    service, _, _ = dependencies

    chain = FakeChain(
        {
            "answer": "The available sources do not answer this question.",
            "sufficient_evidence": False,
            "citations": [],
            "limitations": [],
        }
    )

    monkeypatch.setattr(
        rag_module,
        "RESEARCH_RAG_ANSWER_PROMPT",
        FakePrompt(chain),
    )

    monkeypatch.setattr(
        service,
        "_get_llm",
        lambda: MagicMock(
            with_structured_output=lambda *args, **kwargs: MagicMock()
        ),
    )

    result = service.ask(
        task_id=TASK_ID,
        question="What does the research say?",
        topic="Research topic",
        output_language="english",
    )

    assert result.sufficient_evidence is False
    assert result.citations == []
    assert "do not answer" in result.answer


def test_validate_citations_rejects_short_quotes(dependencies):
    service, _, _ = dependencies

    result = service._validate_citations(
        [
            {
                "chunk_id": CHUNK_ID,
                "quote": "AI",
            }
        ],
        [CHUNK],
    )

    assert result == []


def test_validate_citations_rejects_duplicate_citations(
    dependencies,
):
    service, _, _ = dependencies

    quote = (
        "Artificial intelligence can improve research "
        "efficiency by automating repetitive analysis tasks."
    )

    result = service._validate_citations(
        [
            {
                "chunk_id": CHUNK_ID,
                "quote": quote,
            },
            {
                "chunk_id": CHUNK_ID,
                "quote": quote,
            },
        ],
        [CHUNK],
    )

    assert len(result) == 1


def test_validate_citations_normalizes_whitespace_and_case(
    dependencies,
):
    service, _, _ = dependencies

    result = service._validate_citations(
        [
            {
                "chunk_id": CHUNK_ID,
                "quote": (
                    "ARTIFICIAL INTELLIGENCE CAN IMPROVE "
                    "RESEARCH EFFICIENCY BY AUTOMATING "
                    "REPETITIVE ANALYSIS TASKS."
                ),
            }
        ],
        [CHUNK],
    )

    assert len(result) == 1
