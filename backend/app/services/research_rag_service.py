
import json
import logging
import re
import uuid
from typing import Any

from langchain_groq import ChatGroq
from sqlalchemy.orm import Session

from app.core.config import settings
from app.prompts.research_rag import (
    RESEARCH_RAG_ANSWER_PROMPT,
)
from app.repositories.research_chunk_repository import (
    ResearchChunkRepository,
)
from app.schemas.research_rag import (
    ResearchRAGCitation,
    ResearchRAGResponse,
)
from app.services.research_embedding_service import (
    ResearchEmbeddingService,
)


logger = logging.getLogger(__name__)

MINIMUM_RETRIEVAL_SIMILARITY = 0.25
MAX_CONTEXT_CHUNK_LENGTH = 3500
MAX_CONTEXT_TOTAL_LENGTH = 18000


class ResearchRAGIndexNotReadyError(Exception):
    """Raised when a task does not have a searchable index."""


class ResearchRAGService:
    """Retrieve task-specific research evidence and answer questions."""

    def __init__(
        self,
        db: Session,
        embedding_service: ResearchEmbeddingService | None = None,
        chunk_repository: ResearchChunkRepository | None = None,
    ):
        self.db = db

        self.embedding_service = (
            embedding_service
            or ResearchEmbeddingService()
        )

        self.chunk_repository = (
            chunk_repository
            or ResearchChunkRepository(db)
        )

    @staticmethod
    def _normalize_text(value: str) -> str:
        return re.sub(
            r"\s+",
            " ",
            value,
        ).strip().casefold()

    @staticmethod
    def _compact_text(
        value: Any,
        max_length: int,
    ) -> str:
        if not isinstance(value, str):
            return ""

        value = re.sub(
            r"\s+",
            " ",
            value,
        ).strip()

        if len(value) <= max_length:
            return value

        return value[:max_length].rsplit(
            " ",
            1,
        )[0]

    @staticmethod
    def _get_llm():
        api_key = settings.GROQ_API_KEY.strip()

        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not configured."
            )

        return ChatGroq(
            api_key=api_key,
            model=settings.GROQ_MODEL,
            temperature=0.1,
            max_retries=2,
        )

    def _build_context(
        self,
        chunks: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], int]:
        context = []
        total_length = 0

        for chunk in chunks:
            content = self._compact_text(
                chunk.get("content", ""),
                MAX_CONTEXT_CHUNK_LENGTH,
            )

            if not content:
                continue

            if (
                total_length + len(content)
                > MAX_CONTEXT_TOTAL_LENGTH
            ):
                break

            metadata = chunk.get("metadata") or {}

            item = {
                "chunk_id": chunk["id"],
                "source_id": chunk["source_id"],
                "chunk_type": chunk["chunk_type"],
                "title": metadata.get("title", ""),
                "url": metadata.get("url", ""),
                "content": content,
            }

            context.append(item)
            total_length += len(content)

        return context, total_length

    def _validate_citations(
        self,
        raw_citations: list[Any],
        chunks: list[dict[str, Any]],
    ) -> list[ResearchRAGCitation]:
        chunk_map = {
            str(chunk["id"]): chunk
            for chunk in chunks
        }

        validated = []
        seen = set()

        for item in raw_citations:
            if hasattr(item, "model_dump"):
                item = item.model_dump()

            if not isinstance(item, dict):
                continue

            chunk_id = item.get("chunk_id")
            quote = item.get("quote")

            if not isinstance(chunk_id, str):
                continue

            if not isinstance(quote, str):
                continue

            chunk = chunk_map.get(chunk_id)

            if chunk is None:
                continue

            normalized_quote = self._normalize_text(quote)
            normalized_content = self._normalize_text(
                chunk.get("content", "")
            )

            if len(normalized_quote) < 10:
                continue

            if normalized_quote not in normalized_content:
                continue

            key = (
                chunk_id,
                normalized_quote,
            )

            if key in seen:
                continue

            seen.add(key)

            metadata = chunk.get("metadata") or {}

            validated.append(
                ResearchRAGCitation(
                    chunk_id=chunk_id,
                    source_id=str(chunk["source_id"]),
                    title=metadata.get("title"),
                    url=metadata.get("url"),
                    quote=quote,
                    similarity=float(chunk["similarity"]),
                )
            )

        return validated

    def _build_insufficient_response(
        self,
        task_id: uuid.UUID,
        question: str,
        message: str,
        retrieved_count: int = 0,
    ) -> ResearchRAGResponse:
        return ResearchRAGResponse(
            task_id=str(task_id),
            question=question,
            answer=message,
            sufficient_evidence=False,
            citations=[],
            limitations=[
                "The available indexed research does not provide sufficient evidence."
            ],
            retrieved_chunk_count=retrieved_count,
        )

    def ask(
        self,
        *,
        task_id: uuid.UUID,
        question: str,
        top_k: int = 8,
        topic: str,
        output_language: str,
    ) -> ResearchRAGResponse:
        """
        Retrieve evidence and generate an answer.

        The caller must verify task ownership and completion
        before invoking this method.
        """

        task_id = uuid.UUID(str(task_id))

        question = question.strip()

        query_embedding = self.embedding_service.embed_query(
            question
        )

        chunks = self.chunk_repository.search_similar(
            task_id=task_id,
            query_embedding=query_embedding,
            limit=top_k,
        )

        if not chunks:
            raise ResearchRAGIndexNotReadyError(
                "Research index is not ready yet. "
                "Please try again after indexing completes."
            )

        relevant_chunks = [
            chunk
            for chunk in chunks
            if float(chunk.get("similarity", 0.0))
            >= MINIMUM_RETRIEVAL_SIMILARITY
        ]

        if not relevant_chunks:
            return self._build_insufficient_response(
                task_id=task_id,
                question=question,
                message=(
                    "The indexed research does not contain "
                    "sufficient relevant evidence to answer "
                    "this question."
                ),
                retrieved_count=len(chunks),
            )

        context, _ = self._build_context(
            relevant_chunks
        )

        if not context:
            return self._build_insufficient_response(
                task_id=task_id,
                question=question,
                message=(
                    "No usable research evidence was found."
                ),
                retrieved_count=len(relevant_chunks),
            )

        prompt_context = json.dumps(
            context,
            ensure_ascii=False,
        )

        llm = self._get_llm()

        chain = (
            RESEARCH_RAG_ANSWER_PROMPT
            | llm.with_structured_output(
                dict,
                method="json_mode",
            )
        )

        raw_result = chain.invoke(
            {
                "topic": topic,
                "output_language": output_language,
                "question": question,
                "research_context": prompt_context,
            }
        )

        if not isinstance(raw_result, dict):
            raise ValueError(
                "RAG model returned an invalid response."
            )

        answer = raw_result.get("answer", "")

        if not isinstance(answer, str):
            answer = ""

        answer = answer.strip()

        if not answer:
            raise ValueError(
                "RAG model returned an empty answer."
            )

        raw_citations = raw_result.get(
            "citations",
            [],
        )

        if not isinstance(raw_citations, list):
            raw_citations = []

        citations = self._validate_citations(
            raw_citations,
            relevant_chunks,
        )

        sufficient_evidence = (
            raw_result.get("sufficient_evidence") is True
        )

        if not sufficient_evidence or not citations:
            return self._build_insufficient_response(
                task_id=task_id,
                question=question,
                message=(
                    answer
                    if not sufficient_evidence
                    else (
                        "The generated answer could not be "
                        "supported by validated source quotations. "
                        "There is insufficient verified evidence "
                        "to provide a reliable answer."
                    )
                ),
                retrieved_count=len(relevant_chunks),
            )

        limitations = raw_result.get(
            "limitations",
            [],
        )

        if not isinstance(limitations, list):
            limitations = []

        limitations = [
            self._compact_text(item, 500)
            for item in limitations
            if isinstance(item, str) and item.strip()
        ][:10]

        return ResearchRAGResponse(
            task_id=str(task_id),
            question=question,
            answer=answer,
            sufficient_evidence=True,
            citations=citations,
            limitations=limitations,
            retrieved_chunk_count=len(relevant_chunks),
        )
