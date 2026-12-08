
import uuid
from collections import defaultdict

from sqlalchemy.orm import Session

from app.repositories.knowledge_entity_repository import (
    KnowledgeEntityRepository,
)
from app.repositories.knowledge_evidence_repository import (
    KnowledgeEvidenceRepository,
)
from app.repositories.knowledge_relationship_repository import (
    KnowledgeRelationshipRepository,
)
from app.schemas.knowledge_graph_api import (
    KnowledgeEvidenceResponse,
    KnowledgeGraphEntityBrief,
    KnowledgeGraphEntityListResponse,
    KnowledgeGraphEntityResponse,
    KnowledgeGraphOverviewResponse,
    KnowledgeGraphRelationshipListResponse,
    KnowledgeGraphRelationshipResponse,
)


class KnowledgeGraphEntityNotFoundError(Exception):
    """Raised when a knowledge graph entity cannot be found."""


class KnowledgeGraphRelationshipNotFoundError(Exception):
    """Raised when a relationship cannot be found."""


class KnowledgeGraphQueryService:
    """Read operations for persisted research knowledge graphs."""

    def __init__(self, db: Session):
        self.db = db
        self.entity_repository = KnowledgeEntityRepository(db)
        self.relationship_repository = (
            KnowledgeRelationshipRepository(db)
        )
        self.evidence_repository = KnowledgeEvidenceRepository(db)

    @staticmethod
    def _evidence_response(evidence):
        return KnowledgeEvidenceResponse.model_validate(evidence)

    @staticmethod
    def _entity_brief(entity):
        return KnowledgeGraphEntityBrief.model_validate(entity)

    def get_overview(
        self,
        task_id: uuid.UUID,
    ) -> KnowledgeGraphOverviewResponse:
        entity_count = self.entity_repository.count_by_task(task_id)
        relationship_count = (
            self.relationship_repository.count_by_task(task_id)
        )

        return KnowledgeGraphOverviewResponse(
            task_id=task_id,
            entity_count=entity_count,
            relationship_count=relationship_count,
            entity_type_counts=(
                self.entity_repository.get_type_counts(task_id)
            ),
            relationship_type_counts=(
                self.relationship_repository.get_type_counts(task_id)
            ),
        )

    def get_entities(
        self,
        task_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
        entity_type: str | None = None,
        search: str | None = None,
    ) -> KnowledgeGraphEntityListResponse:
        entities = self.entity_repository.get_paginated_by_task(
            task_id=task_id,
            offset=offset,
            limit=limit,
            entity_type=entity_type,
            search=search,
        )

        total = self.entity_repository.count_by_task(
            task_id=task_id,
            entity_type=entity_type,
            search=search,
        )

        entity_ids = [entity.id for entity in entities]

        evidence_items = self.evidence_repository.get_by_entities(
            entity_ids
        )

        evidence_by_entity = defaultdict(list)

        for evidence in evidence_items:
            evidence_by_entity[evidence.entity_id].append(
                self._evidence_response(evidence)
            )

        items = [
            KnowledgeGraphEntityResponse(
                **{
                    field: getattr(entity, field)
                    for field in (
                        "id",
                        "task_id",
                        "entity_type",
                        "canonical_name",
                        "normalized_name",
                        "description",
                        "aliases",
                        "properties",
                        "created_at",
                        "updated_at",
                    )
                },
                evidence=evidence_by_entity[entity.id],
            )
            for entity in entities
        ]

        return KnowledgeGraphEntityListResponse(
            items=items,
            total=total,
            offset=offset,
            limit=limit,
        )

    def get_entity(
        self,
        task_id: uuid.UUID,
        entity_id: uuid.UUID,
    ) -> KnowledgeGraphEntityResponse:
        entity = self.entity_repository.get_by_id(
            entity_id=entity_id,
            task_id=task_id,
        )

        if entity is None:
            raise KnowledgeGraphEntityNotFoundError(
                "Knowledge graph entity not found."
            )

        evidence = self.evidence_repository.get_by_entity(entity.id)

        return KnowledgeGraphEntityResponse(
            id=entity.id,
            task_id=entity.task_id,
            entity_type=entity.entity_type,
            canonical_name=entity.canonical_name,
            normalized_name=entity.normalized_name,
            description=entity.description,
            aliases=entity.aliases,
            properties=entity.properties,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            evidence=[
                self._evidence_response(item)
                for item in evidence
            ],
        )

    def get_relationships(
        self,
        task_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
        relation_type: str | None = None,
        entity_id: uuid.UUID | None = None,
    ) -> KnowledgeGraphRelationshipListResponse:
        relationships = (
            self.relationship_repository.get_paginated_by_task(
                task_id=task_id,
                offset=offset,
                limit=limit,
                relation_type=relation_type,
                entity_id=entity_id,
            )
        )

        total = self.relationship_repository.count_by_task(
            task_id=task_id,
            relation_type=relation_type,
            entity_id=entity_id,
        )

        entity_ids = list(
            {
                entity_id
                for relationship in relationships
                for entity_id in (
                    relationship.source_entity_id,
                    relationship.target_entity_id,
                )
            }
        )

        entities = self.entity_repository.get_by_ids(
            entity_ids=entity_ids,
            task_id=task_id,
        )

        entities_by_id = {
            entity.id: entity
            for entity in entities
        }

        relationship_ids = [
            relationship.id
            for relationship in relationships
        ]

        evidence_items = (
            self.evidence_repository.get_by_relationships(
                relationship_ids
            )
        )

        evidence_by_relationship = defaultdict(list)

        for evidence in evidence_items:
            evidence_by_relationship[
                evidence.relationship_id
            ].append(self._evidence_response(evidence))

        items = []

        for relationship in relationships:
            source_entity = entities_by_id.get(
                relationship.source_entity_id
            )
            target_entity = entities_by_id.get(
                relationship.target_entity_id
            )

            if source_entity is None or target_entity is None:
                continue

            items.append(
                KnowledgeGraphRelationshipResponse(
                    id=relationship.id,
                    task_id=relationship.task_id,
                    source_entity_id=relationship.source_entity_id,
                    target_entity_id=relationship.target_entity_id,
                    relation_type=relationship.relation_type,
                    description=relationship.description,
                    confidence=float(relationship.confidence),
                    properties=relationship.properties,
                    created_at=relationship.created_at,
                    updated_at=relationship.updated_at,
                    source_entity=self._entity_brief(source_entity),
                    target_entity=self._entity_brief(target_entity),
                    evidence=evidence_by_relationship[
                        relationship.id
                    ],
                )
            )

        return KnowledgeGraphRelationshipListResponse(
            items=items,
            total=total,
            offset=offset,
            limit=limit,
        )

    def get_relationship(
        self,
        task_id: uuid.UUID,
        relationship_id: uuid.UUID,
    ) -> KnowledgeGraphRelationshipResponse:
        relationship = self.relationship_repository.get_by_id(
            relationship_id=relationship_id,
            task_id=task_id,
        )

        if relationship is None:
            raise KnowledgeGraphRelationshipNotFoundError(
                "Knowledge graph relationship not found."
            )

        entities = self.entity_repository.get_by_ids(
            entity_ids=[
                relationship.source_entity_id,
                relationship.target_entity_id,
            ],
            task_id=task_id,
        )

        entities_by_id = {
            entity.id: entity
            for entity in entities
        }

        source_entity = entities_by_id.get(
            relationship.source_entity_id
        )
        target_entity = entities_by_id.get(
            relationship.target_entity_id
        )

        if source_entity is None or target_entity is None:
            raise KnowledgeGraphRelationshipNotFoundError(
                "Knowledge graph relationship not found."
            )

        evidence = self.evidence_repository.get_by_relationship(
            relationship.id
        )

        return KnowledgeGraphRelationshipResponse(
            id=relationship.id,
            task_id=relationship.task_id,
            source_entity_id=relationship.source_entity_id,
            target_entity_id=relationship.target_entity_id,
            relation_type=relationship.relation_type,
            description=relationship.description,
            confidence=float(relationship.confidence),
            properties=relationship.properties,
            created_at=relationship.created_at,
            updated_at=relationship.updated_at,
            source_entity=self._entity_brief(source_entity),
            target_entity=self._entity_brief(target_entity),
            evidence=[
                self._evidence_response(item)
                for item in evidence
            ],
        )
