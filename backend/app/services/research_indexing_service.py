
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.research_chunk_repository import (
    ResearchChunkRepository,
)
from app.services.research_chunking_service import (
    ResearchChunkingService,
)
from app.services.research_embedding_service import (
    DEFAULT_EMBEDDING_MODEL,
    ResearchEmbeddingService,
)


logger = logging.getLogger(__name__)


class ResearchIndexingService:
    """Build and persist searchable research chunks."""

    def __init__(
        self,
        db: Session,
        chunking_service: ResearchChunkingService | None = None,
        embedding_service: ResearchEmbeddingService | None = None,
    ):
        self.db = db

        self.chunk_repository = ResearchChunkRepository(db)

        self.chunking_service = (
            chunking_service
            or ResearchChunkingService()
        )

        self.embedding_service = (
            embedding_service
            or ResearchEmbeddingService()
        )

    def index_research_result(
        self,
        task_id: uuid.UUID,
        research_result: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Replace existing task chunks with newly indexed chunks.

        All database changes happen in one transaction.
        """

        task_id = uuid.UUID(str(task_id))

        try:
            chunks = self.chunking_service.build_chunks(
                task_id=str(task_id),
                research_result=research_result,
            )

            if not chunks:
                logger.warning(
                    "No research chunks generated for task %s",
                    task_id,
                )

                self.chunk_repository.delete_by_task(task_id)
                self.db.commit()

                return {
                    "task_id": str(task_id),
                    "status": "completed",
                    "chunk_count": 0,
                    "message": "No indexable research content found.",
                }

            contents = [
                chunk["content"]
                for chunk in chunks
            ]

            embeddings = self.embedding_service.embed_texts(
                contents
            )

            if len(embeddings) != len(chunks):
                raise RuntimeError(
                    "Embedding count does not match chunk count."
                )

            for chunk, embedding in zip(
                chunks,
                embeddings,
                strict=True,
            ):
                chunk["embedding"] = embedding

            self.chunk_repository.delete_by_task(task_id)

            created_count = self.chunk_repository.create_many(
                chunks=chunks,
                embedding_model=(
                    self.embedding_service.model_name
                ),
            )

            self.db.commit()

            logger.info(
                "Indexed %s research chunks for task %s",
                created_count,
                task_id,
            )

            return {
                "task_id": str(task_id),
                "status": "completed",
                "chunk_count": created_count,
                "embedding_model": (
                    self.embedding_service.model_name
                ),
            }

        except Exception:
            self.db.rollback()

            logger.exception(
                "Research indexing failed for task %s",
                task_id,
            )

            raise

    def get_task_chunk_count(
        self,
        task_id: uuid.UUID,
    ) -> int:
        return self.chunk_repository.count_by_task(
            uuid.UUID(str(task_id))
        )
