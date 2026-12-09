
import uuid
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.research_memory import ResearchMemory


class ResearchMemoryRepository:
    """Database operations for project-scoped persistent research memories."""

    def __init__(self, db: Session):
        self.db = db

    def create_many(
        self,
        memories: list[dict[str, Any]],
        embedding_model: str,
    ) -> int:
        """
        Insert memories without creating duplicates within a project.

        PostgreSQL RETURNING is used to count only rows actually inserted.
        Duplicate project/content_hash combinations are ignored.
        """

        if not memories:
            return 0

        records = []

        for memory in memories:
            metadata = dict(
                memory.get("memory_metadata") or {}
            )

            metadata["embedding_model"] = embedding_model

            records.append(
                {
                    "id": uuid.UUID(str(memory.get("id") or uuid.uuid4())),
                    "project_id": uuid.UUID(str(memory["project_id"])),
                    "task_id": uuid.UUID(str(memory["task_id"])),
                    "memory_type": str(memory["memory_type"]),
                    "content": str(memory["content"]),
                    "content_hash": str(memory["content_hash"]),
                    "embedding": memory["embedding"],
                    "source_references": memory.get(
                        "source_references",
                        [],
                    ),
                    "confidence": float(
                        memory.get("confidence", 0.0)
                    ),
                    "metadata": metadata,
                }
            )

        statement = (
            insert(ResearchMemory)
            .values(records)
            .on_conflict_do_nothing(
                constraint=(
                    "uq_research_memories_project_content_hash"
                )
            )
            .returning(ResearchMemory.id)
        )

        result = self.db.execute(statement)

        inserted_ids = result.scalars().all()

        return len(inserted_ids)

    def delete_by_task(
        self,
        task_id: uuid.UUID,
    ) -> int:
        """Delete memories originating from a specific research task."""

        statement = (
            delete(ResearchMemory)
            .where(ResearchMemory.task_id == task_id)
            .execution_options(synchronize_session=False)
        )

        result = self.db.execute(statement)

        return int(result.rowcount or 0)

    def count_by_project(
        self,
        project_id: uuid.UUID,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(ResearchMemory)
            .where(ResearchMemory.project_id == project_id)
        )

        return int(self.db.scalar(statement) or 0)

    def count_by_task(
        self,
        task_id: uuid.UUID,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(ResearchMemory)
            .where(ResearchMemory.task_id == task_id)
        )

        return int(self.db.scalar(statement) or 0)

    def search_similar(
        self,
        project_id: uuid.UUID,
        query_embedding: list[float],
        limit: int = 8,
        memory_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Search semantically within one project only.

        Project filtering prevents cross-project memory retrieval.
        """

        if limit <= 0 or not query_embedding:
            return []

        distance = ResearchMemory.embedding.cosine_distance(
            query_embedding
        )

        statement = (
            select(
                ResearchMemory,
                distance.label("distance"),
            )
            .where(
                ResearchMemory.project_id == project_id
            )
        )

        if memory_type:
            statement = statement.where(
                ResearchMemory.memory_type == memory_type
            )

        statement = (
            statement
            .order_by(distance)
            .limit(limit)
        )

        rows = self.db.execute(statement).all()

        results = []

        for memory, row_distance in rows:
            results.append(
                {
                    "id": str(memory.id),
                    "project_id": str(memory.project_id),
                    "task_id": str(memory.task_id),
                    "memory_type": memory.memory_type,
                    "content": memory.content,
                    "content_hash": memory.content_hash,
                    "source_references": (
                        memory.source_references or []
                    ),
                    "confidence": memory.confidence,
                    "metadata": memory.memory_metadata or {},
                    "similarity": max(
                        0.0,
                        min(1.0, 1.0 - float(row_distance)),
                    ),
                    "created_at": memory.created_at,
                    "updated_at": memory.updated_at,
                }
            )

        return results
