
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.knowledge_graph_persistence_service import (
    KnowledgeGraphPersistenceService,
)


TASK_ID = uuid.uuid4()

SOURCE_SUMMARIES = [
    {
        "source_id": "source-1",
        "url": "https://example.com/article",
        "title": "Example Research Article",
    },
    {
        "source_id": "source-2",
        "url": "https://example.org/study",
        "title": "Example Study",
    },
]

ENTITIES = [
    {
        "entity_type": "technology",
        "canonical_name": "Python",
        "normalized_name": "python",
        "description": "A programming language.",
        "aliases": ["Python language"],
        "properties": {"category": "programming"},
        "evidence": [
            {
                "source_id": "source-1",
                "quote": "Python is a programming language.",
            },
            {
                "source_id": "source-1",
                "quote": "Python is a programming language.",
            },
        ],
    },
    {
        "entity_type": "organization",
        "canonical_name": "Python Software Foundation",
        "normalized_name": "python software foundation",
        "description": "An organization supporting Python.",
        "aliases": [],
        "properties": {},
        "evidence": [
            {
                "source_id": "source-2",
                "quote": "The Python Software Foundation supports Python.",
            },
        ],
    },
]

RELATIONSHIPS = [
    {
        "source_entity": "python software foundation",
        "target_entity": "python",
        "relation_type": "supports",
        "description": "The organization supports the language.",
        "confidence": 0.9,
        "properties": {"verified": True},
        "evidence": [
            {
                "source_id": "source-2",
                "quote": "The Python Software Foundation supports Python.",
            },
        ],
    },
]


class FakeEntityRepository:
    def __init__(self, db):
        self.db = db
        self.entities = []
        self.deleted_task_ids = []

    def delete_by_task(self, task_id):
        self.deleted_task_ids.append(task_id)

        previous_count = len(self.entities)
        self.entities.clear()

        return previous_count

    def create(
        self,
        task_id,
        entity_type,
        canonical_name,
        normalized_name,
        description=None,
        aliases=None,
        properties=None,
    ):
        entity = SimpleNamespace(
            id=uuid.uuid4(),
            task_id=task_id,
            entity_type=entity_type,
            canonical_name=canonical_name,
            normalized_name=normalized_name,
            description=description,
            aliases=aliases or [],
            properties=properties or {},
        )

        self.entities.append(entity)

        return entity


class FakeRelationshipRepository:
    def __init__(self, db):
        self.db = db
        self.relationships = []

    def create(
        self,
        task_id,
        source_entity_id,
        target_entity_id,
        relation_type,
        description=None,
        confidence=0.5,
        properties=None,
    ):
        relationship = SimpleNamespace(
            id=uuid.uuid4(),
            task_id=task_id,
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            relation_type=relation_type,
            description=description,
            confidence=confidence,
            properties=properties or {},
        )

        self.relationships.append(relationship)

        return relationship


class FakeEvidenceRepository:
    def __init__(self, db):
        self.db = db
        self.entity_evidence = []
        self.relationship_evidence = []

    def create_for_entity(
        self,
        entity_id,
        source_id,
        quote,
        source_url=None,
        source_title=None,
    ):
        evidence = SimpleNamespace(
            entity_id=entity_id,
            relationship_id=None,
            source_id=source_id,
            quote=quote,
            source_url=source_url,
            source_title=source_title,
        )

        self.entity_evidence.append(evidence)

        return evidence

    def create_for_relationship(
        self,
        relationship_id,
        source_id,
        quote,
        source_url=None,
        source_title=None,
    ):
        evidence = SimpleNamespace(
            entity_id=None,
            relationship_id=relationship_id,
            source_id=source_id,
            quote=quote,
            source_url=source_url,
            source_title=source_title,
        )

        self.relationship_evidence.append(evidence)

        return evidence


@pytest.fixture
def persistence_service(monkeypatch):
    import app.services.knowledge_graph_persistence_service as service_module

    fake_db = MagicMock()

    monkeypatch.setattr(
        service_module,
        "KnowledgeEntityRepository",
        FakeEntityRepository,
    )

    monkeypatch.setattr(
        service_module,
        "KnowledgeRelationshipRepository",
        FakeRelationshipRepository,
    )

    monkeypatch.setattr(
        service_module,
        "KnowledgeEvidenceRepository",
        FakeEvidenceRepository,
    )

    service = KnowledgeGraphPersistenceService(fake_db)

    return service, fake_db


def test_persist_saves_entities_relationships_and_evidence(
    persistence_service,
):
    service, db = persistence_service

    result = service.persist(
        task_id=TASK_ID,
        knowledge_entities=ENTITIES,
        knowledge_relationships=RELATIONSHIPS,
        source_summaries=SOURCE_SUMMARIES,
    )

    assert result == {
        "knowledge_entity_count": 2,
        "knowledge_relationship_count": 1,
        "knowledge_entity_evidence_count": 2,
        "knowledge_relationship_evidence_count": 1,
        "knowledge_evidence_count": 3,
    }

    assert len(service.entity_repository.entities) == 2
    assert len(service.relationship_repository.relationships) == 1
    assert len(service.evidence_repository.entity_evidence) == 2
    assert len(service.evidence_repository.relationship_evidence) == 1

    relationship = service.relationship_repository.relationships[0]

    entity_ids = {
        entity.normalized_name: entity.id
        for entity in service.entity_repository.entities
    }

    assert relationship.source_entity_id == entity_ids[
        "python software foundation"
    ]

    assert relationship.target_entity_id == entity_ids["python"]

    evidence = service.evidence_repository.entity_evidence

    assert evidence[0].source_url == "https://example.com/article"
    assert evidence[0].source_title == "Example Research Article"

    # Duplicate evidence with the same source and normalized quote
    # must only be stored once.
    assert len(evidence) == 2

    db.commit.assert_called_once()
    db.rollback.assert_not_called()
    db.flush.assert_called()


def test_persist_replaces_previous_graph_for_task(
    persistence_service,
):
    service, db = persistence_service

    first_result = service.persist(
        task_id=TASK_ID,
        knowledge_entities=ENTITIES,
        knowledge_relationships=RELATIONSHIPS,
        source_summaries=SOURCE_SUMMARIES,
    )

    assert first_result["knowledge_entity_count"] == 2
    assert first_result["knowledge_relationship_count"] == 1

    second_result = service.persist(
        task_id=TASK_ID,
        knowledge_entities=ENTITIES[:1],
        knowledge_relationships=[],
        source_summaries=SOURCE_SUMMARIES,
    )

    assert service.entity_repository.deleted_task_ids == [
        TASK_ID,
        TASK_ID,
    ]

    # The second persistence replaces the previous entities.
    assert len(service.entity_repository.entities) == 1

    assert (
        service.entity_repository.entities[0].canonical_name
        == "Python"
    )

    # Fake repositories do not simulate database CASCADE behavior.
    # Their relationship and evidence lists are therefore not used
    # to verify the replacement result.

    assert second_result == {
        "knowledge_entity_count": 1,
        "knowledge_relationship_count": 0,
        "knowledge_entity_evidence_count": 1,
        "knowledge_relationship_evidence_count": 0,
        "knowledge_evidence_count": 1,
    }

    assert db.commit.call_count == 2
    db.rollback.assert_not_called()


def test_unknown_evidence_source_rolls_back(
    persistence_service,
):
    service, db = persistence_service

    invalid_entities = [
        {
            **ENTITIES[0],
            "evidence": [
                {
                    "source_id": "unknown-source",
                    "quote": "This source does not exist.",
                }
            ],
        }
    ]

    with pytest.raises(
        ValueError,
        match="Unknown evidence source ID",
    ):
        service.persist(
            task_id=TASK_ID,
            knowledge_entities=invalid_entities,
            knowledge_relationships=[],
            source_summaries=SOURCE_SUMMARIES,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_unknown_relationship_endpoint_rolls_back(
    persistence_service,
):
    service, db = persistence_service

    invalid_relationships = [
        {
            "source_entity": "python",
            "target_entity": "unknown entity",
            "relation_type": "related_to",
            "evidence": [
                {
                    "source_id": "source-1",
                    "quote": "Python is a programming language.",
                }
            ],
        }
    ]

    with pytest.raises(
        ValueError,
        match="unknown target entity",
    ):
        service.persist(
            task_id=TASK_ID,
            knowledge_entities=ENTITIES[:1],
            knowledge_relationships=invalid_relationships,
            source_summaries=SOURCE_SUMMARIES,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_entity_without_valid_evidence_rolls_back(
    persistence_service,
):
    service, db = persistence_service

    invalid_entities = [
        {
            **ENTITIES[0],
            "evidence": [],
        }
    ]

    with pytest.raises(
        ValueError,
        match="has no valid evidence",
    ):
        service.persist(
            task_id=TASK_ID,
            knowledge_entities=invalid_entities,
            knowledge_relationships=[],
            source_summaries=SOURCE_SUMMARIES,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_invalid_relationship_confidence_is_clamped(
    persistence_service,
):
    service, db = persistence_service

    relationships = [
        {
            **RELATIONSHIPS[0],
            "confidence": 1.5,
        }
    ]

    service.persist(
        task_id=TASK_ID,
        knowledge_entities=ENTITIES,
        knowledge_relationships=relationships,
        source_summaries=SOURCE_SUMMARIES,
    )

    relationship = service.relationship_repository.relationships[0]

    assert relationship.confidence == 1.0

    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_empty_graph_replaces_previous_graph(
    persistence_service,
):
    service, db = persistence_service

    result = service.persist(
        task_id=TASK_ID,
        knowledge_entities=[],
        knowledge_relationships=[],
        source_summaries=SOURCE_SUMMARIES,
    )

    assert result == {
        "knowledge_entity_count": 0,
        "knowledge_relationship_count": 0,
        "knowledge_entity_evidence_count": 0,
        "knowledge_relationship_evidence_count": 0,
        "knowledge_evidence_count": 0,
    }

    assert service.entity_repository.deleted_task_ids == [TASK_ID]

    db.commit.assert_called_once()
    db.rollback.assert_not_called()
