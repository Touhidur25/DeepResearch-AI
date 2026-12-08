
import uuid

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.models.knowledge_entity import KnowledgeEntity


class KnowledgeEntityRepository:
    """Database operations for knowledge entities."""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        task_id: uuid.UUID,
        entity_type: str,
        canonical_name: str,
        normalized_name: str,
        description: str | None = None,
        aliases: list | None = None,
        properties: dict | None = None,
    ) -> KnowledgeEntity:
        entity = KnowledgeEntity(
            task_id=task_id,
            entity_type=entity_type,
            canonical_name=canonical_name,
            normalized_name=normalized_name,
            description=description,
            aliases=aliases or [],
            properties=properties or {},
        )

        self.db.add(entity)

        return entity

    def get_by_id(
        self,
        entity_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> KnowledgeEntity | None:
        statement = select(KnowledgeEntity).where(
            KnowledgeEntity.id == entity_id,
            KnowledgeEntity.task_id == task_id,
        )

        return self.db.scalar(statement)

    def get_by_ids(
        self,
        entity_ids: list[uuid.UUID],
        task_id: uuid.UUID,
    ) -> list[KnowledgeEntity]:
        if not entity_ids:
            return []

        statement = (
            select(KnowledgeEntity)
            .where(
                KnowledgeEntity.id.in_(entity_ids),
                KnowledgeEntity.task_id == task_id,
            )
            .order_by(KnowledgeEntity.canonical_name.asc())
        )

        return list(self.db.scalars(statement).all())

    def get_by_task(
        self,
        task_id: uuid.UUID,
    ) -> list[KnowledgeEntity]:
        statement = (
            select(KnowledgeEntity)
            .where(KnowledgeEntity.task_id == task_id)
            .order_by(KnowledgeEntity.canonical_name.asc())
        )

        return list(self.db.scalars(statement).all())

    def get_paginated_by_task(
        self,
        task_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
        entity_type: str | None = None,
        search: str | None = None,
    ) -> list[KnowledgeEntity]:
        statement = select(KnowledgeEntity).where(
            KnowledgeEntity.task_id == task_id
        )

        if entity_type:
            statement = statement.where(
                KnowledgeEntity.entity_type == entity_type
            )

        if search:
            search_pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    KnowledgeEntity.canonical_name.ilike(
                        search_pattern
                    ),
                    KnowledgeEntity.normalized_name.ilike(
                        search_pattern
                    ),
                    KnowledgeEntity.description.ilike(
                        search_pattern
                    ),
                )
            )

        statement = (
            statement
            .order_by(
                KnowledgeEntity.canonical_name.asc(),
                KnowledgeEntity.id.asc(),
            )
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def count_by_task(
        self,
        task_id: uuid.UUID,
        entity_type: str | None = None,
        search: str | None = None,
    ) -> int:
        statement = select(func.count(KnowledgeEntity.id)).where(
            KnowledgeEntity.task_id == task_id
        )

        if entity_type:
            statement = statement.where(
                KnowledgeEntity.entity_type == entity_type
            )

        if search:
            search_pattern = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    KnowledgeEntity.canonical_name.ilike(
                        search_pattern
                    ),
                    KnowledgeEntity.normalized_name.ilike(
                        search_pattern
                    ),
                    KnowledgeEntity.description.ilike(
                        search_pattern
                    ),
                )
            )

        return self.db.scalar(statement) or 0

    def get_type_counts(
        self,
        task_id: uuid.UUID,
    ) -> dict[str, int]:
        statement = (
            select(
                KnowledgeEntity.entity_type,
                func.count(KnowledgeEntity.id),
            )
            .where(KnowledgeEntity.task_id == task_id)
            .group_by(KnowledgeEntity.entity_type)
            .order_by(KnowledgeEntity.entity_type.asc())
        )

        return {
            entity_type: count
            for entity_type, count in self.db.execute(statement).all()
        }

    def delete_by_task(
        self,
        task_id: uuid.UUID,
    ) -> int:
        statement = delete(KnowledgeEntity).where(
            KnowledgeEntity.task_id == task_id
        )

        result = self.db.execute(statement)

        return result.rowcount or 0
