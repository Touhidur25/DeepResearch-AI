
from unittest.mock import patch

from app.agents.knowledge_graph_extractor import (
    _is_exact_evidence,
    extract_knowledge_graph,
)


def test_empty_source_summaries_skip_llm():
    """Empty source summaries should not trigger an LLM call."""

    with patch(
        "app.agents.knowledge_graph_extractor._get_llm",
        side_effect=AssertionError(
            "LLM should not be called for empty summaries."
        ),
    ):
        result = extract_knowledge_graph(
            {
                "topic": "Python programming language",
                "source_summaries": [],
            }
        )

    assert result == {
        "knowledge_entities": [],
        "knowledge_relationships": [],
        "knowledge_entity_count": 0,
        "knowledge_relationship_count": 0,
    }


def test_knowledge_graph_extraction_with_groq():
    """
    Test actual Knowledge Graph extraction using Groq.

    This test makes one real LLM call.
    """

    source_summaries = [
        {
            "source_id": "python-source-1",
            "title": "Python History",
            "url": "https://example.com/python-history",
            "summary": (
                "Python was created by Guido van Rossum "
                "and first released in 1991."
            ),
            "key_points": [
                (
                    "Python was created by Guido van Rossum "
                    "and first released in 1991."
                ),
                (
                    "Python was developed at Centrum Wiskunde "
                    "& Informatica (CWI)."
                ),
            ],
            "important_claims": [
                (
                    "Guido van Rossum created the Python "
                    "programming language."
                ),
            ],
            "evidence_quotes": [
                (
                    "Python was created by Guido van Rossum "
                    "and first released in 1991."
                ),
                (
                    "The language was developed at Centrum "
                    "Wiskunde & Informatica (CWI) in the Netherlands."
                ),
            ],
            "extracted_content": (
                "Python was created by Guido van Rossum "
                "and first released in 1991. "
                "The language was developed at Centrum "
                "Wiskunde & Informatica (CWI) in the Netherlands."
            ),
        },
        {
            "source_id": "python-source-2",
            "title": "Python Programming Language",
            "url": "https://example.com/python-language",
            "summary": (
                "Python is a high-level, general-purpose "
                "programming language. Guido van Rossum "
                "began implementing Python in December 1989."
            ),
            "key_points": [
                (
                    "Python is a high-level, general-purpose "
                    "programming language."
                ),
                (
                    "Guido van Rossum began implementing "
                    "Python in December 1989."
                ),
            ],
            "important_claims": [
                (
                    "Python is a general-purpose programming "
                    "language created by Guido van Rossum."
                ),
            ],
            "evidence_quotes": [
                (
                    "Python is a high-level, general-purpose "
                    "programming language."
                ),
                (
                    "Guido van Rossum began implementing "
                    "Python in December 1989."
                ),
            ],
            "extracted_content": (
                "Python is a high-level, general-purpose "
                "programming language. "
                "Guido van Rossum began implementing "
                "Python in December 1989."
            ),
        },
    ]

    result = extract_knowledge_graph(
        {
            "topic": "History and development of Python",
            "depth": "intermediate",
            "mode": "quick",
            "output_language": "english",
            "source_summaries": source_summaries,
        }
    )

    entities = result["knowledge_entities"]
    relationships = result["knowledge_relationships"]

    # Basic extraction checks
    assert isinstance(entities, list)
    assert isinstance(relationships, list)

    assert len(entities) >= 2, (
        "Expected at least two extracted entities."
    )

    assert len(relationships) >= 1, (
        "Expected at least one extracted relationship."
    )

    assert result["knowledge_entity_count"] == len(entities)

    assert (
        result["knowledge_relationship_count"]
        == len(relationships)
    )

    # Every entity must have validated evidence.
    valid_source_ids = {
        item["source_id"]
        for item in source_summaries
    }

    entity_names = {
        entity["normalized_name"]
        for entity in entities
    }

    for entity in entities:
        assert entity["canonical_name"]
        assert entity["normalized_name"]
        assert entity["entity_type"]

        assert entity["entity_type"] in {
            "person",
            "organization",
            "concept",
            "technology",
            "location",
            "event",
            "product",
            "method",
            "other",
        }

        assert entity["evidence"], (
            f"Entity has no valid evidence: "
            f"{entity['canonical_name']}"
        )

        for evidence in entity["evidence"]:
            assert evidence["source_id"] in valid_source_ids

            matching_source = next(
                item
                for item in source_summaries
                if item["source_id"] == evidence["source_id"]
            )

            assert _is_exact_evidence(
                evidence["quote"],
                matching_source["extracted_content"],
            ), (
                f"Invalid entity evidence: "
                f"{entity['canonical_name']}"
            )

    # Duplicate entities should already be merged.
    entity_keys = [
        (
            entity["entity_type"],
            entity["normalized_name"],
        )
        for entity in entities
    ]

    assert len(entity_keys) == len(set(entity_keys)), (
        "Duplicate entities were not merged."
    )

    # Every relationship must reference existing entities.
    for relationship in relationships:
        assert relationship["source_entity"] in entity_names

        assert relationship["target_entity"] in entity_names

        assert (
            relationship["source_entity"]
            != relationship["target_entity"]
        )

        assert relationship["relation_type"]

        assert 0.0 <= relationship["confidence"] <= 1.0

        assert relationship["evidence"], (
            "Relationship has no valid evidence."
        )

        for evidence in relationship["evidence"]:
            assert evidence["source_id"] in valid_source_ids

            matching_source = next(
                item
                for item in source_summaries
                if item["source_id"] == evidence["source_id"]
            )

            assert _is_exact_evidence(
                evidence["quote"],
                matching_source["extracted_content"],
            ), (
                f"Invalid relationship evidence: "
                f"{relationship['relation_type']}"
            )

    print("\nKnowledge Graph Extraction Results")
    print("----------------------------------")
    print(f"Entities extracted: {len(entities)}")
    print(f"Relationships extracted: {len(relationships)}")
    print("Entity evidence validation: PASSED")
    print("Relationship evidence validation: PASSED")
    print("Duplicate entity validation: PASSED")
