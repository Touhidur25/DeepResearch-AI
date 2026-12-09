
import uuid
from typing import Any

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.models.research_chunk import ResearchChunk


class ResearchChunkRepository:
    """Database operations for task-scoped research chunks."""

    def __init__(self, db: Session):
        self.db = db

    def delete_by_task(
        self,
        task_id: uuid.UUID,
    ) -> int:
        statement = (
            delete(ResearchChunk)
            .where(ResearchChunk.task_id == task_id)
            .execution_options(synchronize_session=False)
        )

        result = self.db.execute(statement)

        return int(result.rowcount or 0)

    def create_many(
        self,
        chunks: list[dict[str, Any]],
        embedding_model: str,
    ) -> int:
        if not chunks:
            return 0

        records = []

        for chunk in chunks:
            records.append(
                ResearchChunk(
                    task_id=uuid.UUID(str(chunk["task_id"])),
                    source_id=str(chunk["source_id"]),
                    chunk_type=str(chunk["chunk_type"]),
                    chunk_index=int(chunk["chunk_index"]),
                    content=str(chunk["content"]),
                    content_hash=str(chunk["content_hash"]),
                    embedding=chunk["embedding"],
                    chunk_metadata=chunk.get(
                        "chunk_metadata",
                        {},
                    ),
                    embedding_model=embedding_model,
                )
            )

        self.db.add_all(records)
        self.db.flush()

        return len(records)

    def count_by_task(
        self,
        task_id: uuid.UUID,
    ) -> int:
        from sqlalchemy import func

        statement = (
            select(func.count())
            .select_from(ResearchChunk)
            .where(ResearchChunk.task_id == task_id)
        )

        return int(self.db.scalar(statement) or 0)

    def search_similar(
        self,
        task_id: uuid.UUID,
        query_embedding: list[float],
        limit: int = 8,
        chunk_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Search semantically within one research task only.

        Cosine distance is used for ranking.
        """

        if limit <= 0:
            return []

        if not query_embedding:
            return []

        statement = (
            select(
                ResearchChunk,
                ResearchChunk.embedding.cosine_distance(
                    query_embedding
                ).label("distance"),
            )
            .where(
                ResearchChunk.task_id == task_id
            )
        )

        if chunk_type:
            statement = statement.where(
                ResearchChunk.chunk_type == chunk_type
            )

        statement = (
            statement
            .order_by(
                ResearchChunk.embedding.cosine_distance(
                    query_embedding
                )
            )
            .limit(limit)
        )

        rows = self.db.execute(statement).all()

        results = []

        for chunk, distance in rows:
            results.append(
                {
                    "id": str(chunk.id),
                    "task_id": str(chunk.task_id),
                    "source_id": chunk.source_id,
                    "chunk_type": chunk.chunk_type,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "content_hash": chunk.content_hash,
                    "metadata": chunk.chunk_metadata or {},
                    "embedding_model": chunk.embedding_model,
                    "similarity": max(
                        0.0,
                        min(1.0, 1.0 - float(distance)),
                    ),
                }
            )

        return results
