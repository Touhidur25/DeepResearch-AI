
import pytest

from app.agents.knowledge_graph_extractor import (
    _build_relationships,
    _merge_entities,
    _prepare_source_summaries,
    _validate_evidence,
)
from app.schemas.knowledge_graph import (
    ExtractedKnowledgeEntity,
    ExtractedKnowledgeRelationship,
    KnowledgeGraphExtraction,
)


SOURCE_MAP = {
    "source-1": {
        "source_id": "source-1",
        "title": "Artificial Intelligence",
        "url": "https://example.com/ai",
        "extracted_content": (
            "Artificial intelligence is a field of computer science. "
            "Machine learning is a subset of artificial intelligence. "
            "Deep learning uses neural networks."
        ),
    },
    "source-2": {
        "source_id": "source-2",
        "title": "Machine Learning",
        "url": "https://example.com/ml",
        "extracted_content": (
            "Machine learning enables systems to learn from data. "
            "Deep learning uses neural networks with multiple layers."
        ),
    },
}


def _entity(
    name,
    entity_type="concept",
    quote=(
        "Artificial intelligence is a field of computer science."
    ),
    source_id="source-1",
    aliases=None,
):
    return {
        "name": name,
        "entity_type": entity_type,
        "description": f"Description of {name}",
        "aliases": aliases or [],
        "properties": {},
        "evidence": [
            {
                "source_id": source_id,
                "quote": quote,
            }
        ],
    }


def _relationship(
    source_entity,
    target_entity,
    relation_type="related_to",
    quote=(
        "Machine learning is a subset of artificial intelligence."
    ),
    source_id="source-1",
):
    return {
        "source_entity": source_entity,
        "target_entity": target_entity,
        "relation_type": relation_type,
        "description": "A supported relationship.",
        "confidence": 0.9,
        "properties": {},
        "evidence": [
            {
                "source_id": source_id,
                "quote": quote,
            }
        ],
    }


def test_exact_evidence_is_accepted():
    evidence = [
        {
            "source_id": "source-1",
            "quote": (
                "Artificial intelligence is a field of computer science."
            ),
        }
    ]

    result = _validate_evidence(
        evidence,
        SOURCE_MAP,
    )

    assert len(result) == 1
    assert result[0]["source_id"] == "source-1"


def test_whitespace_difference_in_evidence_is_accepted():
    evidence = [
        {
            "source_id": "source-1",
            "quote": (
                "Artificial intelligence is a field\n"
                "of computer science."
            ),
        }
    ]

    result = _validate_evidence(
        evidence,
        SOURCE_MAP,
    )

    assert len(result) == 1


def test_fabricated_evidence_is_rejected():
    evidence = [
        {
            "source_id": "source-1",
            "quote": "Artificial intelligence will replace every human job.",
        }
    ]

    result = _validate_evidence(
        evidence,
        SOURCE_MAP,
    )

    assert result == []


def test_unknown_source_id_is_rejected():
    evidence = [
        {
            "source_id": "unknown-source",
            "quote": (
                "Artificial intelligence is a field of computer science."
            ),
        }
    ]

    result = _validate_evidence(
        evidence,
        SOURCE_MAP,
    )

    assert result == []


def test_duplicate_evidence_is_removed():
    quote = (
        "Artificial intelligence is a field of computer science."
    )

    evidence = [
        {
            "source_id": "source-1",
            "quote": quote,
        },
        {
            "source_id": "source-1",
            "quote": quote,
        },
    ]

    result = _validate_evidence(
        evidence,
        SOURCE_MAP,
    )

    assert len(result) == 1


def test_duplicate_entities_are_merged():
    entities, lookup = _merge_entities(
        [
            _entity("Artificial Intelligence"),
            _entity("  Artificial   Intelligence  "),
        ],
        SOURCE_MAP,
    )

    assert len(entities) == 1

    assert (
        entities[0]["canonical_name"]
        == "Artificial Intelligence"
    )

    assert lookup["artificial intelligence"] == (
        "artificial intelligence"
    )

    assert len(entities[0]["evidence"]) == 1


def test_invalid_entity_evidence_rejects_entity():
    entities, _ = _merge_entities(
        [
            _entity(
                "Fake Entity",
                quote="This statement does not exist in the source.",
            )
        ],
        SOURCE_MAP,
    )

    assert entities == []


def test_invalid_entity_type_rejects_entity():
    invalid_entity = _entity("Example Entity")
    invalid_entity["entity_type"] = "invalid_type"

    entities, _ = _merge_entities(
        [invalid_entity],
        SOURCE_MAP,
    )

    assert entities == []


def test_relationship_requires_existing_entities():
    entities, lookup = _merge_entities(
        [
            _entity("Artificial Intelligence"),
        ],
        SOURCE_MAP,
    )

    relationships = _build_relationships(
        [
            _relationship(
                "Artificial Intelligence",
                "Unknown Entity",
            )
        ],
        entities,
        lookup,
        SOURCE_MAP,
    )

    assert relationships == []


def test_relationship_rejects_self_reference():
    entities, lookup = _merge_entities(
        [
            _entity("Artificial Intelligence"),
        ],
        SOURCE_MAP,
    )

    relationships = _build_relationships(
        [
            _relationship(
                "Artificial Intelligence",
                "Artificial Intelligence",
            )
        ],
        entities,
        lookup,
        SOURCE_MAP,
    )

    assert relationships == []


def test_relationship_with_fabricated_evidence_is_rejected():
    entities, lookup = _merge_entities(
        [
            _entity("Artificial Intelligence"),
            _entity(
                "Machine Learning",
                quote=(
                    "Machine learning is a subset of artificial intelligence."
                ),
            ),
        ],
        SOURCE_MAP,
    )

    relationships = _build_relationships(
        [
            _relationship(
                "Artificial Intelligence",
                "Machine Learning",
                quote="Artificial intelligence controls the entire universe.",
            )
        ],
        entities,
        lookup,
        SOURCE_MAP,
    )

    assert relationships == []


def test_valid_relationship_is_accepted():
    entities, lookup = _merge_entities(
        [
            _entity("Artificial Intelligence"),
            _entity(
                "Machine Learning",
                quote=(
                    "Machine learning is a subset of artificial intelligence."
                ),
            ),
        ],
        SOURCE_MAP,
    )

    relationships = _build_relationships(
        [
            _relationship(
                "Artificial Intelligence",
                "Machine Learning",
                relation_type="contains",
            )
        ],
        entities,
        lookup,
        SOURCE_MAP,
    )

    assert len(relationships) == 1

    assert relationships[0]["relation_type"] == "contains"

    assert relationships[0]["source_entity"] == (
        "artificial intelligence"
    )

    assert relationships[0]["target_entity"] == (
        "machine learning"
    )


def test_duplicate_relationships_are_merged():
    entities, lookup = _merge_entities(
        [
            _entity("Artificial Intelligence"),
            _entity(
                "Machine Learning",
                quote=(
                    "Machine learning is a subset of artificial intelligence."
                ),
            ),
        ],
        SOURCE_MAP,
    )

    relationships = _build_relationships(
        [
            _relationship(
                "Artificial Intelligence",
                "Machine Learning",
                relation_type="contains",
            ),
            _relationship(
                "Artificial Intelligence",
                "Machine Learning",
                relation_type="contains",
            ),
        ],
        entities,
        lookup,
        SOURCE_MAP,
    )

    assert len(relationships) == 1
    assert len(relationships[0]["evidence"]) == 1


def test_relationship_confidence_is_clamped():
    entities, lookup = _merge_entities(
        [
            _entity("Artificial Intelligence"),
            _entity(
                "Machine Learning",
                quote=(
                    "Machine learning is a subset of artificial intelligence."
                ),
            ),
        ],
        SOURCE_MAP,
    )

    relationship = _relationship(
        "Artificial Intelligence",
        "Machine Learning",
    )
    relationship["confidence"] = 1.5

    relationships = _build_relationships(
        [relationship],
        entities,
        lookup,
        SOURCE_MAP,
    )

    assert relationships[0]["confidence"] == 1.0


def test_source_summaries_keep_original_content_locally():
    summaries = [
        {
            "source_id": "source-1",
            "title": "Artificial Intelligence",
            "summary": "A summary.",
            "key_points": ["A key point."],
            "important_claims": ["An important claim."],
            "evidence_quotes": [
                "Artificial intelligence is a field of computer science."
            ],
            "extracted_content": SOURCE_MAP["source-1"][
                "extracted_content"
            ],
        }
    ]

    prepared, source_map = _prepare_source_summaries(
        summaries
    )

    assert len(prepared) == 1

    assert "extracted_content" not in prepared[0]

    assert source_map["source-1"]["extracted_content"] == (
        SOURCE_MAP["source-1"]["extracted_content"]
    )


def test_knowledge_graph_schema_accepts_valid_entity():
    entity = ExtractedKnowledgeEntity(
        name="Artificial Intelligence",
        entity_type="concept",
        evidence=[
            {
                "source_id": "source-1",
                "quote": (
                    "Artificial intelligence is a field of computer science."
                ),
            }
        ],
    )

    assert entity.name == "Artificial Intelligence"


def test_knowledge_graph_schema_rejects_invalid_confidence():
    with pytest.raises(ValueError):
        ExtractedKnowledgeRelationship(
            source_entity="A",
            target_entity="B",
            relation_type="related_to",
            confidence=1.5,
            evidence=[
                {
                    "source_id": "source-1",
                    "quote": "A sufficiently long evidence quotation.",
                }
            ],
        )


def test_knowledge_graph_extraction_defaults_to_empty_lists():
    result = KnowledgeGraphExtraction()

    assert result.entities == []
    assert result.relationships == []
