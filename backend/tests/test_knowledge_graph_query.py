
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.services.knowledge_graph_query_service as service_module
from app.services.knowledge_graph_query_service import (
    KnowledgeGraphEntityNotFoundError,
    KnowledgeGraphQueryService,
    KnowledgeGraphRelationshipNotFoundError,
)


TASK_ID = uuid.uuid4()
NOW = datetime.now(UTC)


def make_entity(
    name="Python",
    entity_type="technology",
    task_id=TASK_ID,
):
    return SimpleNamespace(
        id=uuid.uuid4(),
        task_id=task_id,
        entity_type=entity_type,
        canonical_name=name,
        normalized_name=name.lower(),
        description=f"{name} description",
        aliases=[],
        properties={},
        created_at=NOW,
        updated_at=NOW,
    )


def make_evidence(
    entity_id=None,
    relationship_id=None,
    source_id="source-1",
):
    return SimpleNamespace(
        id=uuid.uuid4(),
        entity_id=entity_id,
        relationship_id=relationship_id,
        source_id=source_id,
        source_url="https://example.com/article",
        source_title="Example Article",
        quote="Python is a programming language.",
        created_at=NOW,
    )


def make_relationship(source, target):
    return SimpleNamespace(
        id=uuid.uuid4(),
        task_id=TASK_ID,
        source_entity_id=source.id,
        target_entity_id=target.id,
        relation_type="supports",
        description="One entity supports another.",
        confidence=Decimal("0.900"),
        properties={"verified": True},
        created_at=NOW,
        updated_at=NOW,
    )


class FakeEntityRepository:
    def __init__(self, db):
        self.db = db
        self.entities = []
        self.list_calls = []
        self.count_calls = []

    def count_by_task(
        self,
        task_id,
        entity_type=None,
        search=None,
    ):
        self.count_calls.append(
            (task_id, entity_type, search)
        )

        items = [
            entity
            for entity in self.entities
            if entity.task_id == task_id
        ]

        if entity_type:
            items = [
                entity
                for entity in items
                if entity.entity_type == entity_type
            ]

        if search:
            items = [
                entity
                for entity in items
                if search.lower()
                in entity.canonical_name.lower()
            ]

        return len(items)

    def get_type_counts(self, task_id):
        return {
            "technology": 2,
            "organization": 1,
        }

    def get_paginated_by_task(
        self,
        task_id,
        offset=0,
        limit=20,
        entity_type=None,
        search=None,
    ):
        self.list_calls.append(
            {
                "task_id": task_id,
                "offset": offset,
                "limit": limit,
                "entity_type": entity_type,
                "search": search,
            }
        )

        items = [
            entity
            for entity in self.entities
            if entity.task_id == task_id
        ]

        if entity_type:
            items = [
                entity
                for entity in items
                if entity.entity_type == entity_type
            ]

        if search:
            items = [
                entity
                for entity in items
                if search.lower()
                in entity.canonical_name.lower()
            ]

        return items[offset : offset + limit]

    def get_by_id(self, entity_id, task_id):
        return next(
            (
                entity
                for entity in self.entities
                if entity.id == entity_id
                and entity.task_id == task_id
            ),
            None,
        )

    def get_by_ids(self, entity_ids, task_id):
        return [
            entity
            for entity in self.entities
            if entity.id in entity_ids
            and entity.task_id == task_id
        ]


class FakeRelationshipRepository:
    def __init__(self, db):
        self.db = db
        self.relationships = []
        self.list_calls = []

    def count_by_task(
        self,
        task_id,
        relation_type=None,
        entity_id=None,
    ):
        items = [
            relationship
            for relationship in self.relationships
            if relationship.task_id == task_id
        ]

        if relation_type:
            items = [
                relationship
                for relationship in items
                if relationship.relation_type == relation_type
            ]

        if entity_id:
            items = [
                relationship
                for relationship in items
                if entity_id
                in (
                    relationship.source_entity_id,
                    relationship.target_entity_id,
                )
            ]

        return len(items)

    def get_type_counts(self, task_id):
        return {"supports": 1}

    def get_paginated_by_task(
        self,
        task_id,
        offset=0,
        limit=20,
        relation_type=None,
        entity_id=None,
    ):
        self.list_calls.append(
            {
                "task_id": task_id,
                "offset": offset,
                "limit": limit,
                "relation_type": relation_type,
                "entity_id": entity_id,
            }
        )

        items = [
            relationship
            for relationship in self.relationships
            if relationship.task_id == task_id
        ]

        if relation_type:
            items = [
                relationship
                for relationship in items
                if relationship.relation_type == relation_type
            ]

        if entity_id:
            items = [
                relationship
                for relationship in items
                if entity_id
                in (
                    relationship.source_entity_id,
                    relationship.target_entity_id,
                )
            ]

        return items[offset : offset + limit]

    def get_by_id(self, relationship_id, task_id):
        return next(
            (
                relationship
                for relationship in self.relationships
                if relationship.id == relationship_id
                and relationship.task_id == task_id
            ),
            None,
        )


class FakeEvidenceRepository:
    def __init__(self, db):
        self.db = db
        self.evidence = []

    def get_by_entities(self, entity_ids):
        return [
            item
            for item in self.evidence
            if item.entity_id in entity_ids
        ]

    def get_by_entity(self, entity_id):
        return [
            item
            for item in self.evidence
            if item.entity_id == entity_id
        ]

    def get_by_relationships(self, relationship_ids):
        return [
            item
            for item in self.evidence
            if item.relationship_id in relationship_ids
        ]

    def get_by_relationship(self, relationship_id):
        return [
            item
            for item in self.evidence
            if item.relationship_id == relationship_id
        ]


@pytest.fixture
def query_service(monkeypatch):
    db = MagicMock()

    entity_repository = FakeEntityRepository(db)
    relationship_repository = FakeRelationshipRepository(db)
    evidence_repository = FakeEvidenceRepository(db)

    monkeypatch.setattr(
        service_module,
        "KnowledgeEntityRepository",
        lambda session: entity_repository,
    )
    monkeypatch.setattr(
        service_module,
        "KnowledgeRelationshipRepository",
        lambda session: relationship_repository,
    )
    monkeypatch.setattr(
        service_module,
        "KnowledgeEvidenceRepository",
        lambda session: evidence_repository,
    )

    service = KnowledgeGraphQueryService(db)

    return (
        service,
        entity_repository,
        relationship_repository,
        evidence_repository,
    )


def test_get_overview_returns_counts_and_type_breakdown(
    query_service,
):
    service, entities, relationships, _ = query_service

    result = service.get_overview(TASK_ID)

    assert result.task_id == TASK_ID
    assert result.entity_count == 0
    assert result.relationship_count == 0
    assert result.entity_type_counts == {
        "technology": 2,
        "organization": 1,
    }
    assert result.relationship_type_counts == {
        "supports": 1,
    }


def test_get_entities_returns_items_and_evidence(
    query_service,
):
    service, entities, _, evidence = query_service

    python_entity = make_entity()
    organization = make_entity(
        name="Python Software Foundation",
        entity_type="organization",
    )

    entities.entities.extend([python_entity, organization])

    python_evidence = make_evidence(
        entity_id=python_entity.id,
    )
    evidence.evidence.append(python_evidence)

    result = service.get_entities(
        task_id=TASK_ID,
        offset=0,
        limit=20,
    )

    assert result.total == 2
    assert len(result.items) == 2
    assert result.items[0].canonical_name == "Python"
    assert len(result.items[0].evidence) == 1
    assert result.items[0].evidence[0].source_id == "source-1"
    assert result.items[1].evidence == []


def test_get_entities_applies_pagination_and_filters(
    query_service,
):
    service, entities, _, _ = query_service

    entities.entities.extend(
        [
            make_entity("Python"),
            make_entity("Python Software Foundation", "organization"),
            make_entity("Java", "technology"),
        ]
    )

    result = service.get_entities(
        task_id=TASK_ID,
        offset=1,
        limit=1,
        entity_type="technology",
        search="",
    )

    assert result.total == 2
    assert result.offset == 1
    assert result.limit == 1
    assert len(result.items) == 1
    assert result.items[0].canonical_name == "Java"

    assert entities.list_calls[-1]["offset"] == 1
    assert entities.list_calls[-1]["limit"] == 1
    assert entities.list_calls[-1]["entity_type"] == "technology"


def test_get_entity_returns_detail_and_evidence(
    query_service,
):
    service, entities, _, evidence = query_service

    entity = make_entity()
    entities.entities.append(entity)

    evidence.evidence.append(
        make_evidence(entity_id=entity.id)
    )

    result = service.get_entity(
        task_id=TASK_ID,
        entity_id=entity.id,
    )

    assert result.id == entity.id
    assert result.canonical_name == "Python"
    assert len(result.evidence) == 1


def test_get_entity_raises_when_entity_does_not_exist(
    query_service,
):
    service, _, _, _ = query_service

    with pytest.raises(
        KnowledgeGraphEntityNotFoundError,
        match="entity not found",
    ):
        service.get_entity(
            task_id=TASK_ID,
            entity_id=uuid.uuid4(),
        )


def test_get_relationships_returns_endpoint_entities_and_evidence(
    query_service,
):
    service, entities, relationships, evidence = query_service

    source = make_entity("Python")
    target = make_entity(
        "Python Software Foundation",
        "organization",
    )

    entities.entities.extend([source, target])

    relationship = make_relationship(source, target)
    relationships.relationships.append(relationship)

    evidence.evidence.append(
        make_evidence(
            relationship_id=relationship.id,
        )
    )

    result = service.get_relationships(
        task_id=TASK_ID,
        offset=0,
        limit=20,
    )

    assert result.total == 1
    assert len(result.items) == 1

    item = result.items[0]

    assert item.source_entity.id == source.id
    assert item.source_entity.canonical_name == "Python"
    assert item.target_entity.id == target.id
    assert item.target_entity.canonical_name == (
        "Python Software Foundation"
    )
    assert item.relation_type == "supports"
    assert item.confidence == pytest.approx(0.9)
    assert len(item.evidence) == 1


def test_get_relationships_applies_filters(
    query_service,
):
    service, entities, relationships, _ = query_service

    source = make_entity("Python")
    target = make_entity("Python Software Foundation", "organization")

    entities.entities.extend([source, target])

    relationship = make_relationship(source, target)
    relationships.relationships.append(relationship)

    result = service.get_relationships(
        task_id=TASK_ID,
        offset=0,
        limit=10,
        relation_type="supports",
        entity_id=source.id,
    )

    assert result.total == 1
    assert len(result.items) == 1

    call = relationships.list_calls[-1]

    assert call["relation_type"] == "supports"
    assert call["entity_id"] == source.id


def test_get_relationships_skips_relationship_with_missing_endpoint(
    query_service,
):
    service, entities, relationships, _ = query_service

    source = make_entity("Python")
    target = make_entity("Python Software Foundation", "organization")

    entities.entities.append(source)

    relationship = make_relationship(source, target)
    relationships.relationships.append(relationship)

    result = service.get_relationships(
        task_id=TASK_ID,
    )

    assert result.total == 1
    assert result.items == []


def test_get_relationship_returns_detail_and_evidence(
    query_service,
):
    service, entities, relationships, evidence = query_service

    source = make_entity("Python")
    target = make_entity("Python Software Foundation", "organization")

    entities.entities.extend([source, target])

    relationship = make_relationship(source, target)
    relationships.relationships.append(relationship)

    evidence.evidence.append(
        make_evidence(
            relationship_id=relationship.id,
        )
    )

    result = service.get_relationship(
        task_id=TASK_ID,
        relationship_id=relationship.id,
    )

    assert result.id == relationship.id
    assert result.source_entity.id == source.id
    assert result.target_entity.id == target.id
    assert result.confidence == pytest.approx(0.9)
    assert len(result.evidence) == 1


def test_get_relationship_raises_when_relationship_does_not_exist(
    query_service,
):
    service, _, _, _ = query_service

    with pytest.raises(
        KnowledgeGraphRelationshipNotFoundError,
        match="relationship not found",
    ):
        service.get_relationship(
            task_id=TASK_ID,
            relationship_id=uuid.uuid4(),
        )


def test_get_relationship_raises_when_endpoint_entity_is_missing(
    query_service,
):
    service, entities, relationships, _ = query_service

    source = make_entity("Python")
    target = make_entity("Python Software Foundation", "organization")

    entities.entities.append(source)

    relationship = make_relationship(source, target)
    relationships.relationships.append(relationship)

    with pytest.raises(KnowledgeGraphRelationshipNotFoundError):
        service.get_relationship(
            task_id=TASK_ID,
            relationship_id=relationship.id,
        )
