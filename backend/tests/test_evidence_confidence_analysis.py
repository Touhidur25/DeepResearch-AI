
from app.agents.evidence_confidence_analyzer import (
    analyze_evidence_confidence,
)


def test_evidence_confidence_analysis_with_groq():
    state = {
        "topic": "PostgreSQL indexing and database performance",

        "findings": [
            {
                "finding": (
                    "PostgreSQL supports multiple indexing "
                    "methods for different query patterns."
                ),
                "explanation": (
                    "Multiple indexing methods are available."
                ),
                "confidence": "high",
                "verification_status": "verified",
                "verified_source_ids": [
                    "source-1",
                    "source-2",
                    "source-3",
                ],
                "unsupported_source_ids": [],
                "verification_confidence": "high",
                "evidence": [
                    {
                        "source_id": "source-1",
                        "quote": (
                            "PostgreSQL supports several types of "
                            "indexes to improve query performance."
                        ),
                    },
                    {
                        "source_id": "source-2",
                        "quote": (
                            "Different index types are suitable "
                            "for different query patterns."
                        ),
                    },
                    {
                        "source_id": "source-3",
                        "quote": (
                            "PostgreSQL provides multiple index "
                            "methods including B-tree and GIN."
                        ),
                    },
                ],
            },
            {
                "finding": (
                    "PostgreSQL indexes always improve "
                    "database performance."
                ),
                "explanation": (
                    "The available evidence supports indexing "
                    "benefits in some situations."
                ),
                "confidence": "medium",
                "verification_status": "partially_supported",
                "verified_source_ids": [
                    "source-1",
                ],
                "unsupported_source_ids": [
                    "source-2",
                ],
                "verification_confidence": "medium",
                "evidence": [
                    {
                        "source_id": "source-1",
                        "quote": (
                            "PostgreSQL supports several types of "
                            "indexes to improve query performance."
                        ),
                    },
                ],
            },
            {
                "finding": (
                    "PostgreSQL is always faster than "
                    "other relational databases."
                ),
                "explanation": (
                    "Available sources do not establish a "
                    "universal performance advantage."
                ),
                "confidence": "low",
                "verification_status": "conflicting",
                "verified_source_ids": [
                    "source-4",
                ],
                "unsupported_source_ids": [
                    "source-5",
                ],
                "verification_confidence": "low",
                "evidence": [
                    {
                        "source_id": "source-4",
                        "quote": (
                            "Database performance depends on "
                            "workload and configuration."
                        ),
                    },
                ],
            },
        ],

        "source_summaries": [
            {
                "source_id": "source-1",
                "url": "https://www.postgresql.org/docs/current/indexes.html",
                "source_category": "official_documentation",
                "credibility_score": 0.95,
                "extracted_content": (
                    "PostgreSQL supports several types of "
                    "indexes to improve query performance. "
                    "Indexes can help retrieve rows more efficiently."
                ),
            },
            {
                "source_id": "source-2",
                "url": "https://www.enterprisedb.com/postgres-tutorials",
                "source_category": "technical_article",
                "credibility_score": 0.85,
                "extracted_content": (
                    "Different index types are suitable "
                    "for different query patterns. "
                    "Index selection depends on query conditions."
                ),
            },
            {
                "source_id": "source-3",
                "url": "https://www.percona.com/blog/",
                "source_category": "technical_article",
                "credibility_score": 0.85,
                "extracted_content": (
                    "PostgreSQL provides multiple index "
                    "methods including B-tree and GIN. "
                    "Each index method has different use cases."
                ),
            },
            {
                "source_id": "source-4",
                "url": "https://example.org/database-performance",
                "source_category": "technical_article",
                "credibility_score": 0.65,
                "extracted_content": (
                    "Database performance depends on "
                    "workload and configuration. "
                    "Different database systems perform "
                    "differently under different workloads."
                ),
            },
            {
                "source_id": "source-5",
                "url": "https://example.net/database-benchmarks",
                "source_category": "research_article",
                "credibility_score": 0.75,
                "extracted_content": (
                    "Benchmark results vary depending on "
                    "hardware, configuration, and workload."
                ),
            },
        ],

        "assessed_sources": [
            {
                "source_id": "source-1",
                "relevance_score": 0.95,
                "authority_score": 0.95,
                "content_quality_score": 0.90,
                "evidence_quality_score": 0.90,
            },
            {
                "source_id": "source-2",
                "relevance_score": 0.90,
                "authority_score": 0.85,
                "content_quality_score": 0.85,
                "evidence_quality_score": 0.85,
            },
            {
                "source_id": "source-3",
                "relevance_score": 0.85,
                "authority_score": 0.80,
                "content_quality_score": 0.85,
                "evidence_quality_score": 0.85,
            },
            {
                "source_id": "source-4",
                "relevance_score": 0.75,
                "authority_score": 0.65,
                "content_quality_score": 0.70,
                "evidence_quality_score": 0.70,
            },
            {
                "source_id": "source-5",
                "relevance_score": 0.80,
                "authority_score": 0.75,
                "content_quality_score": 0.75,
                "evidence_quality_score": 0.75,
            },
        ],

        "contradictions": [
            {
                "topic": "Database performance comparison",
                "classification": "direct_contradiction",
                "classification_reason": (
                    "The sources present conflicting "
                    "performance claims."
                ),
                "position_a_source_ids": [
                    "source-4",
                ],
                "position_b_source_ids": [
                    "source-5",
                ],
            },
        ],
    }

    result = analyze_evidence_confidence(state)

    print("\n========== EVIDENCE CONFIDENCE TEST ==========")

    print(
        "Final Stage:",
        result["current_stage"],
    )

    print(
        "Progress:",
        result["progress"],
    )

    print(
        "Assessment Count:",
        result["confidence_assessment_count"],
    )

    print(
        "Overall Confidence:",
        result["overall_confidence"],
    )

    print(
        "Evidence Limitations:",
        result["evidence_limitations"],
    )

    for index, assessment in enumerate(
        result["finding_confidence_assessments"],
        start=1,
    ):
        print(f"\nFinding {index}:")
        print("Finding:", assessment["finding"])
        print(
            "Verification:",
            assessment["verification_status"],
        )
        print(
            "Confidence Score:",
            assessment["confidence_score"],
        )
        print(
            "Confidence Level:",
            assessment["confidence_level"],
        )
        print(
            "Evidence Strength:",
            assessment["evidence_strength"],
        )
        print(
            "Agreement:",
            assessment["agreement_level"],
        )
        print(
            "Supporting Sources:",
            assessment["supporting_source_count"],
        )
        print(
            "Related Contradictions:",
            len(assessment["related_contradictions"]),
        )
        print(
            "Limitations:",
            assessment["limitations"],
        )

    print("\n==============================================")

    assert result["current_stage"] == (
        "evidence_confidence_analysis_completed"
    )

    assert result["progress"] == 100

    assert result["confidence_assessment_count"] == 3

    assert len(
        result["finding_confidence_assessments"]
    ) == 3

    assessments = result["finding_confidence_assessments"]

    verified = assessments[0]
    partially_supported = assessments[1]
    conflicting = assessments[2]

    assert verified["verification_status"] == "verified"
    assert verified["supporting_source_count"] == 3

    assert (
        partially_supported["verification_status"]
        == "partially_supported"
    )

    assert partially_supported["supporting_source_count"] == 1
    assert partially_supported["confidence_score"] <= 59

    assert conflicting["verification_status"] == "conflicting"
    assert conflicting["supporting_source_count"] == 1
    assert conflicting["confidence_score"] <= 39

    assert conflicting["related_contradictions"]

    for assessment in assessments:
        assert assessment["evidence_strength"] in {
            "strong",
            "moderate",
            "limited",
            "insufficient",
        }

        assert assessment["agreement_level"] in {
            "consistent",
            "mixed",
            "conflicting",
            "unclear",
        }

        assert 0 <= assessment["confidence_score"] <= 100
