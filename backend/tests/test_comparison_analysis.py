
from copy import deepcopy

from app.agents.comparison_engine import analyze_comparison


def test_comparison_analysis_with_groq():
    source_summaries = [
        {
            "source_id": "source_postgresql",
            "title": "PostgreSQL Documentation",
            "summary": (
                "PostgreSQL is an advanced open-source relational "
                "database system. It supports transactions, advanced "
                "indexing, JSONB, extensibility, and strong "
                "transactional consistency."
            ),
            "extracted_content": (
                "PostgreSQL supports transactions and provides "
                "strong transactional consistency. It also supports "
                "advanced indexing features, JSONB data types, "
                "extensibility, and advanced query capabilities."
            ),
        },
        {
            "source_id": "source_mysql",
            "title": "MySQL Documentation",
            "summary": (
                "MySQL is a widely used relational database system. "
                "It supports transactions through transactional "
                "storage engines and provides replication and "
                "high availability capabilities."
            ),
            "extracted_content": (
                "MySQL supports transactions through transactional "
                "storage engines. It provides replication "
                "capabilities, high availability features, "
                "and broad ecosystem support."
            ),
        },
    ]

    findings = [
        {
            "finding": "PostgreSQL supports transactions",
            "explanation": (
                "PostgreSQL supports transactions and provides "
                "strong transactional consistency."
            ),
            "verification_status": "verified",
            "verified_source_ids": ["source_postgresql"],
            "unsupported_source_ids": [],
            "verification_confidence": "high",
        },
        {
            "finding": "MySQL supports transactions",
            "explanation": (
                "MySQL supports transactions through transactional "
                "storage engines."
            ),
            "verification_status": "verified",
            "verified_source_ids": ["source_mysql"],
            "unsupported_source_ids": [],
            "verification_confidence": "high",
        },
    ]

    state = {
        "topic": (
            "Comparison of PostgreSQL and MySQL "
            "for modern backend applications"
        ),
        "output_language": "english",
        "mode": "quick",
        "source_summaries": source_summaries,
        "findings": findings,
        "verified_findings": deepcopy(findings),
        "contradictions": [],
        "common_themes": [],
        "progress": 90,
        "current_stage": "pros_cons_analysis_completed",
    }

    original_state = deepcopy(state)

    result = analyze_comparison(state)

    # Basic result validation
    assert isinstance(result, dict)
    assert result["current_stage"] == "comparison_analysis_completed"
    assert result["progress"] == 95

    # Subject validation
    subjects = result["subjects"]

    assert isinstance(subjects, list)
    assert len(subjects) >= 2

    subject_names = {
        subject["name"].strip().casefold()
        for subject in subjects
    }

    assert len(subject_names) >= 2

    known_source_ids = {
        source["source_id"]
        for source in source_summaries
    }

    for subject in subjects:
        assert subject["name"]
        assert subject["related_source_ids"]

        for source_id in subject["related_source_ids"]:
            assert source_id in known_source_ids

    # Criteria validation
    criteria = result["criteria"]

    assert isinstance(criteria, list)
    assert len(criteria) >= 1

    for criterion in criteria:
        assert criterion["name"]

        evaluations = criterion["evaluations"]

        evaluated_subjects = {
            evaluation["subject_name"].strip().casefold()
            for evaluation in evaluations
        }

        assert len(evaluated_subjects) >= 2
        assert evaluated_subjects.issubset(subject_names)

        for evaluation in evaluations:
            assert evaluation["assessment"]
            assert evaluation["evidence"]
            assert evaluation["related_source_ids"]

            for evidence in evaluation["evidence"]:
                source_id = evidence["source_id"]
                quote = evidence["quote"]

                source = next(
                    (
                        item
                        for item in source_summaries
                        if item["source_id"] == source_id
                    ),
                    None,
                )

                assert source is not None
                assert quote.casefold() in (
                    source["extracted_content"].casefold()
                )

    # Best-fit scenario validation
    scenarios = result["best_fit_scenarios"]

    assert isinstance(scenarios, list)

    for scenario in scenarios:
        assert scenario["suitable_subjects"]
        assert scenario["evidence"]

        assert all(
            name.strip().casefold() in subject_names
            for name in scenario["suitable_subjects"]
        )

        for evidence in scenario["evidence"]:
            source = next(
                (
                    item
                    for item in source_summaries
                    if item["source_id"] == evidence["source_id"]
                ),
                None,
            )

            assert source is not None
            assert evidence["quote"].casefold() in (
                source["extracted_content"].casefold()
            )

    # Verify that input state was not mutated
    assert state == original_state

    print("\nComparison Engine Groq Integration Test")
    print("---------------------------------------")
    print("Comparison subjects:", result["subject_count"])
    print("Comparison criteria:", result["criterion_count"])
    print("Best-fit scenarios:", len(scenarios))
    print(
        "Comparison confidence:",
        result["comparison_confidence"],
    )
    print("Progress:", result["progress"])
    print("Stage:", result["current_stage"])
    print("Original state mutation: None")
