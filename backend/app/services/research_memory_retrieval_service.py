
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.research_memory_repository import (
    ResearchMemoryRepository,
)
from app.services.research_embedding_service import (
    ResearchEmbeddingService,
)


logger = logging.getLogger(__name__)


class ResearchMemoryRetrievalService:
    """Retrieve relevant persistent memories within one project."""

    DEFAULT_LIMIT = 8
    MIN_SIMILARITY = 0.35
    MAX_CONTENT_LENGTH = 1500
    MAX_SOURCE_REFERENCES = 5

    def __init__(
        self,
        db: Session,
        embedding_service: ResearchEmbeddingService | None = None,
        repository: ResearchMemoryRepository | None = None,
    ):
        self.db = db
        self.embedding_service = (
            embedding_service or ResearchEmbeddingService()
        )
        self.repository = (
            repository or ResearchMemoryRepository(db)
        )

    def retrieve_project_memories(
        self,
        project_id: uuid.UUID,
        topic: str,
        limit: int = DEFAULT_LIMIT,
    ) -> list[dict[str, Any]]:
        """
        Retrieve semantically relevant memories from one project.

        The project_id filter is enforced by the repository.
        Low-similarity memories are excluded.
        """

        if not isinstance(project_id, uuid.UUID):
            raise TypeError(
                "project_id must be a UUID."
            )

        if not isinstance(topic, str) or not topic.strip():
            return []

        if limit <= 0:
            return []

        query_embedding = self.embedding_service.embed_query(
            topic.strip()
        )

        memories = self.repository.search_similar(
            project_id=project_id,
            query_embedding=query_embedding,
            limit=limit,
        )

        relevant_memories = []

        for memory in memories:
            if str(memory.get("project_id")) != str(project_id):
                logger.warning(
                    "Ignoring memory returned for a different project."
                )
                continue

            similarity = float(
                memory.get("similarity", 0.0)
            )

            if similarity < self.MIN_SIMILARITY:
                continue

            content = memory.get("content")

            if not isinstance(content, str) or not content.strip():
                continue

            source_references = memory.get(
                "source_references",
                [],
            )

            if not isinstance(source_references, list):
                source_references = []

            relevant_memories.append(
                {
                    "memory_id": str(memory.get("id", "")),
                    "memory_type": str(
                        memory.get("memory_type", "context")
                    ),
                    "content": content.strip()[
                        :self.MAX_CONTENT_LENGTH
                    ],
                    "confidence": max(
                        0.0,
                        min(
                            1.0,
                            float(memory.get("confidence", 0.0)),
                        ),
                    ),
                    "similarity": similarity,
                    "source_references": [
                        reference
                        for reference in source_references[
                            :self.MAX_SOURCE_REFERENCES
                        ]
                        if isinstance(reference, dict)
                    ],
                    "source_task_id": str(
                        memory.get("task_id", "")
                    ),
                }
            )

        return relevant_memories
