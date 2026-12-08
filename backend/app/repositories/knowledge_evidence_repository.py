
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.knowledge_evidence import KnowledgeEvidence


class KnowledgeEvidenceRepository:
    """Database operations for knowledge graph evidence."""

    def __init__(self, db: Session):
        self.db = db

    def create_for_entity(
        self,
        entity_id: uuid.UUID,
        source_id: str,
        quote: str,
        source_url: str | None = None,
        source_title: str | None = None,
    ) -> KnowledgeEvidence:
        evidence = KnowledgeEvidence(
            entity_id=entity_id,
            relationship_id=None,
            source_id=source_id,
            source_url=source_url,
            source_title=source_title,
            quote=quote,
        )

        self.db.add(evidence)

        return evidence

    def create_for_relationship(
        self,
        relationship_id: uuid.UUID,
        source_id: str,
        quote: str,
        source_url: str | None = None,
        source_title: str | None = None,
    ) -> KnowledgeEvidence:
        evidence = KnowledgeEvidence(
            entity_id=None,
            relationship_id=relationship_id,
            source_id=source_id,
            source_url=source_url,
            source_title=source_title,
            quote=quote,
        )

        self.db.add(evidence)

        return evidence

    def get_by_entity(
        self,
        entity_id: uuid.UUID,
    ) -> list[KnowledgeEvidence]:
        statement = (
            select(KnowledgeEvidence)
            .where(KnowledgeEvidence.entity_id == entity_id)
            .order_by(
                KnowledgeEvidence.created_at.asc(),
                KnowledgeEvidence.id.asc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def get_by_entities(
        self,
        entity_ids: list[uuid.UUID],
    ) -> list[KnowledgeEvidence]:
        if not entity_ids:
            return []

        statement = (
            select(KnowledgeEvidence)
            .where(KnowledgeEvidence.entity_id.in_(entity_ids))
            .order_by(
                KnowledgeEvidence.created_at.asc(),
                KnowledgeEvidence.id.asc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def get_by_relationship(
        self,
        relationship_id: uuid.UUID,
    ) -> list[KnowledgeEvidence]:
        statement = (
            select(KnowledgeEvidence)
            .where(
                KnowledgeEvidence.relationship_id == relationship_id
            )
            .order_by(
                KnowledgeEvidence.created_at.asc(),
                KnowledgeEvidence.id.asc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def get_by_relationships(
        self,
        relationship_ids: list[uuid.UUID],
    ) -> list[KnowledgeEvidence]:
        if not relationship_ids:
            return []

        statement = (
            select(KnowledgeEvidence)
            .where(
                KnowledgeEvidence.relationship_id.in_(
                    relationship_ids
                )
            )
            .order_by(
                KnowledgeEvidence.created_at.asc(),
                KnowledgeEvidence.id.asc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def get_by_source(
        self,
        source_id: str,
    ) -> list[KnowledgeEvidence]:
        statement = (
            select(KnowledgeEvidence)
            .where(KnowledgeEvidence.source_id == source_id)
            .order_by(
                KnowledgeEvidence.created_at.asc(),
                KnowledgeEvidence.id.asc(),
            )
        )

        return list(self.db.scalars(statement).all())
