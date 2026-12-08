
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.knowledge_relationship import KnowledgeRelationship


class KnowledgeRelationshipRepository:
    """Database operations for knowledge relationships."""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        task_id: uuid.UUID,
        source_entity_id: uuid.UUID,
        target_entity_id: uuid.UUID,
        relation_type: str,
        description: str | None = None,
        confidence: float = 0.5,
        properties: dict | None = None,
    ) -> KnowledgeRelationship:
        relationship = KnowledgeRelationship(
            task_id=task_id,
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            relation_type=relation_type,
            description=description,
            confidence=confidence,
            properties=properties or {},
        )

        self.db.add(relationship)

        return relationship

    def get_by_id(
        self,
        relationship_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> KnowledgeRelationship | None:
        statement = select(KnowledgeRelationship).where(
            KnowledgeRelationship.id == relationship_id,
            KnowledgeRelationship.task_id == task_id,
        )

        return self.db.scalar(statement)

    def get_by_task(
        self,
        task_id: uuid.UUID,
    ) -> list[KnowledgeRelationship]:
        statement = (
            select(KnowledgeRelationship)
            .where(KnowledgeRelationship.task_id == task_id)
            .order_by(KnowledgeRelationship.relation_type.asc())
        )

        return list(self.db.scalars(statement).all())

    def get_paginated_by_task(
        self,
        task_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
        relation_type: str | None = None,
        entity_id: uuid.UUID | None = None,
    ) -> list[KnowledgeRelationship]:
        statement = select(KnowledgeRelationship).where(
            KnowledgeRelationship.task_id == task_id
        )

        if relation_type:
            statement = statement.where(
                KnowledgeRelationship.relation_type == relation_type
            )

        if entity_id:
            statement = statement.where(
                or_(
                    KnowledgeRelationship.source_entity_id == entity_id,
                    KnowledgeRelationship.target_entity_id == entity_id,
                )
            )

        statement = (
            statement
            .order_by(
                KnowledgeRelationship.relation_type.asc(),
                KnowledgeRelationship.id.asc(),
            )
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def count_by_task(
        self,
        task_id: uuid.UUID,
        relation_type: str | None = None,
        entity_id: uuid.UUID | None = None,
    ) -> int:
        statement = select(
            func.count(KnowledgeRelationship.id)
        ).where(
            KnowledgeRelationship.task_id == task_id
        )

        if relation_type:
            statement = statement.where(
                KnowledgeRelationship.relation_type == relation_type
            )

        if entity_id:
            statement = statement.where(
                or_(
                    KnowledgeRelationship.source_entity_id == entity_id,
                    KnowledgeRelationship.target_entity_id == entity_id,
                )
            )

        return self.db.scalar(statement) or 0

    def get_type_counts(
        self,
        task_id: uuid.UUID,
    ) -> dict[str, int]:
        statement = (
            select(
                KnowledgeRelationship.relation_type,
                func.count(KnowledgeRelationship.id),
            )
            .where(KnowledgeRelationship.task_id == task_id)
            .group_by(KnowledgeRelationship.relation_type)
            .order_by(KnowledgeRelationship.relation_type.asc())
        )

        return {
            relation_type: count
            for relation_type, count in self.db.execute(statement).all()
        }
