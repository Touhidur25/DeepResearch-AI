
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
from app.services.research_memory_extraction_service import (
    ResearchMemoryExtractionService,
)


logger = logging.getLogger(__name__)


class ResearchMemoryIndexingService:
    """Extract, embed, and persist reusable project research memories."""

    def __init__(
        self,
        db: Session,
        extraction_service: (
            ResearchMemoryExtractionService | None
        ) = None,
        embedding_service: ResearchEmbeddingService | None = None,
    ):
        self.db = db

        self.memory_repository = ResearchMemoryRepository(db)

        self.extraction_service = (
            extraction_service
            or ResearchMemoryExtractionService()
        )

        self.embedding_service = (
            embedding_service
            or ResearchEmbeddingService()
        )

    def index_research_memory(
        self,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        research_result: dict[str, Any],
        task_topic: str | None = None,
    ) -> dict[str, Any]:
        """
        Extract and persist project-scoped memories.

        Existing memories are preserved. Duplicate content within
        the same project is ignored by the database constraint.
        """

        project_id = uuid.UUID(str(project_id))
        task_id = uuid.UUID(str(task_id))

        try:
            memories = self.extraction_service.extract_memories(
                project_id=str(project_id),
                task_id=str(task_id),
                research_result=research_result,
                task_topic=task_topic,
            )

            if not memories:
                logger.info(
                    "No reusable research memories generated for task %s",
                    task_id,
                )

                self.db.commit()

                return {
                    "project_id": str(project_id),
                    "task_id": str(task_id),
                    "status": "completed",
                    "memory_count": 0,
                    "inserted_count": 0,
                    "message": "No reusable research memories found.",
                }

            contents = [
                memory["content"]
                for memory in memories
            ]

            embeddings = self.embedding_service.embed_texts(
                contents
            )

            if len(embeddings) != len(memories):
                raise RuntimeError(
                    "Embedding count does not match memory count."
                )

            for memory, embedding in zip(
                memories,
                embeddings,
                strict=True,
            ):
                if len(embedding) != 384:
                    raise ValueError(
                        "Research memory embedding must have 384 dimensions."
                    )

                memory["embedding"] = embedding

            inserted_count = self.memory_repository.create_many(
                memories=memories,
                embedding_model=self.embedding_service.model_name,
            )

            self.db.commit()

            total_project_memories = (
                self.memory_repository.count_by_project(project_id)
            )

            logger.info(
                "Indexed %s new research memories for task %s "
                "in project %s",
                inserted_count,
                task_id,
                project_id,
            )

            return {
                "project_id": str(project_id),
                "task_id": str(task_id),
                "status": "completed",
                "memory_count": len(memories),
                "inserted_count": inserted_count,
                "project_memory_count": total_project_memories,
                "embedding_model": self.embedding_service.model_name,
            }

        except Exception:
            self.db.rollback()

            logger.exception(
                "Research memory indexing failed for task %s "
                "in project %s",
                task_id,
                project_id,
            )

            raise

    def get_project_memory_count(
        self,
        project_id: uuid.UUID,
    ) -> int:
        return self.memory_repository.count_by_project(
            uuid.UUID(str(project_id))
        )
