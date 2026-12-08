import pytest

from app.agents import comparison_engine
from app.schemas.comparison import (
    ComparisonAnalysis,
    ComparisonCriterion,
    ComparisonEvaluation,
    ComparisonEvidence,
    ComparisonScenario,
    ComparisonSubject,
)


SOURCE_A_CONTENT = (
    "PostgreSQL supports advanced indexing features and "
    "provides strong transactional consistency for applications."
)

SOURCE_B_CONTENT = (
    "MySQL provides a widely used relational database system "
    "with support for transactional storage engines."
)


def get_original_contents():
    return {
        "source_a": SOURCE_A_CONTENT,
        "source_b": SOURCE_B_CONTENT,
    }


def make_evidence(source_id, quote):
    return ComparisonEvidence(
        source_id=source_id,
        quote=quote,
    )


def make_subject(name, source_id):
    return ComparisonSubject(
        name=name,
        description=f"{name} database system",
        related_source_ids=[source_id],
    )


def make_evaluation(name, source_id, quote):
    return ComparisonEvaluation(
        subject_name=name,
        assessment=(
            f"{name} has evidence-supported characteristics "
            "under this comparison criterion."
        ),
        evidence_strength="moderate",
        context="Based on the supplied research source.",
        related_source_ids=[source_id],
        evidence=[
            make_evidence(source_id, quote)
        ],
    )


class FakeStructuredLLM:
    def __init__(self, response):
        self.response = response
        self.prompt = None

    def invoke(self, prompt):
        self.prompt = prompt
        return self.response


class FakeLLM:
    def __init__(self, response):
        self.structured_llm = FakeStructuredLLM(response)

    def with_structured_output(self, schema, method):
        assert schema is ComparisonAnalysis
        assert method == "json_mode"
        return self.structured_llm


def make_valid_analysis():
    return ComparisonAnalysis(
        topic="PostgreSQL vs MySQL",
        subjects=[
            make_subject("PostgreSQL", "source_a"),
            make_subject("MySQL", "source_b"),
        ],
        criteria=[
            ComparisonCriterion(
                name="Database characteristics",
                description="Characteristics reported by the sources.",
                evaluations=[
                    make_evaluation(
                        "PostgreSQL",
                        "source_a",
                        (
                            "PostgreSQL supports advanced indexing features "
                            "and provides strong transactional consistency"
                        ),
                    ),
                    make_evaluation(
                        "MySQL",
                        "source_b",
                        (
                            "MySQL provides a widely used relational "
                            "database system with support for transactional "
                            "storage engines"
                        ),
                    ),
                ],
            )
        ],
        overall_comparison=(
            "Both database systems have different characteristics "
            "supported by the supplied research."
        ),
        best_fit_scenarios=[
            ComparisonScenario(
                scenario="Applications requiring advanced indexing",
                suitable_subjects=["PostgreSQL"],
                rationale=(
                    "The supplied source explicitly describes "
                    "PostgreSQL's advanced indexing features."
                ),
                related_source_ids=["source_a"],
                evidence=[
                    make_evidence(
                        "source_a",
                        (
                            "PostgreSQL supports advanced indexing features "
                            "and provides strong transactional consistency"
                        ),
                    )
                ],
            )
        ],
        limitations=[
            "The comparison uses limited source coverage."
        ],
        comparison_confidence="moderate",
    )


def make_state():
    return {
        "topic": "PostgreSQL vs MySQL",
        "output_language": "english",
        "source_summaries": [
            {
                "source_id": "source_a",
                "title": "PostgreSQL Research",
                "summary": "Research about PostgreSQL.",
                "key_points": [
                    "Advanced indexing",
                    "Transactional consistency",
                ],
                "important_claims": [],
                "evidence_quotes": [],
                "limitations": [],
                "extracted_content": SOURCE_A_CONTENT,
            },
            {
                "source_id": "source_b",
                "title": "MySQL Research",
                "summary": "Research about MySQL.",
                "key_points": [
                    "Relational database",
                    "Transactional storage engines",
                ],
                "important_claims": [],
                "evidence_quotes": [],
                "limitations": [],
                "extracted_content": SOURCE_B_CONTENT,
            },
        ],
        "verified_findings": [],
        "findings": [],
        "contradictions": [],
        "common_themes": [
            "Relational databases",
            "Database characteristics",
        ],
    }


class ComparisonValidationTests:

    def test_valid_source_ids_are_preserved(self):
        result = comparison_engine._validate_source_ids(
            ["source_a", "source_b"],
            {"source_a", "source_b"},
        )

        assert result == ["source_a", "source_b"]

    def test_unknown_source_ids_are_rejected(self):
        result = comparison_engine._validate_source_ids(
            ["source_a", "unknown_source"],
            {"source_a", "source_b"},
        )

        assert result == ["source_a"]

    def test_duplicate_source_ids_are_removed(self):
        result = comparison_engine._validate_source_ids(
            ["source_a", "source_a", "source_b"],
            {"source_a", "source_b"},
        )

        assert result == ["source_a", "source_b"]

    def test_fabricated_evidence_is_rejected(self):
        evidence = [
            make_evidence(
                "source_a",
                "This quotation does not exist in the original source.",
            )
        ]

        result = comparison_engine._validate_evidence(
            ["source_a"],
            evidence,
            get_original_contents(),
        )

        assert result == []

    def test_valid_evidence_is_accepted(self):
        quote = (
            "PostgreSQL supports advanced indexing features "
            "and provides strong transactional consistency"
        )

        evidence = [
            make_evidence("source_a", quote)
        ]

        result = comparison_engine._validate_evidence(
            ["source_a"],
            evidence,
            get_original_contents(),
        )

        assert len(result) == 1
        assert result[0]["source_id"] == "source_a"
        assert result[0]["quote"] == quote

    def test_evidence_from_undeclared_source_is_rejected(self):
        evidence = [
            make_evidence(
                "source_b",
                (
                    "MySQL provides a widely used relational "
                    "database system"
                ),
            )
        ]

        result = comparison_engine._validate_evidence(
            ["source_a"],
            evidence,
            get_original_contents(),
        )

        assert result == []

    def test_subject_with_unknown_source_is_rejected(self):
        subjects = [
            ComparisonSubject(
                name="Unknown Database",
                related_source_ids=["unknown_source"],
            )
        ]

        result = comparison_engine._validate_subjects(
            subjects,
            get_original_contents(),
        )

        assert result == []

    def test_duplicate_subject_names_are_removed(self):
        subjects = [
            make_subject("PostgreSQL", "source_a"),
            make_subject("postgresql", "source_b"),
        ]

        result = comparison_engine._validate_subjects(
            subjects,
            get_original_contents(),
        )

        assert len(result) == 1

    def test_criterion_requires_two_valid_subjects(self):
        criterion = ComparisonCriterion(
            name="Database characteristics",
            evaluations=[
                make_evaluation(
                    "PostgreSQL",
                    "source_a",
                    (
                        "PostgreSQL supports advanced indexing features "
                        "and provides strong transactional consistency"
                    ),
                )
            ],
        )

        result = comparison_engine._validate_criteria(
            [criterion],
            {"postgresql", "mysql"},
            get_original_contents(),
        )

        assert result == []

    def test_valid_criterion_with_two_subjects_is_accepted(self):
        analysis = make_valid_analysis()

        result = comparison_engine._validate_criteria(
            analysis.criteria,
            {"postgresql", "mysql"},
            get_original_contents(),
        )

        assert len(result) == 1
        assert len(result[0]["evaluations"]) == 2

    def test_scenario_with_unknown_subject_is_filtered(self):
        scenario = ComparisonScenario(
            scenario="Applications requiring advanced indexing",
            suitable_subjects=[
                "PostgreSQL",
                "Unknown Database",
            ],
            rationale=(
                "PostgreSQL has source-supported indexing features."
            ),
            related_source_ids=["source_a"],
            evidence=[
                make_evidence(
                    "source_a",
                    (
                        "PostgreSQL supports advanced indexing features "
                        "and provides strong transactional consistency"
                    ),
                )
            ],
        )

        result = comparison_engine._validate_scenarios(
            [scenario],
            {"postgresql", "mysql"},
            get_original_contents(),
        )

        assert len(result) == 1
        assert result[0]["suitable_subjects"] == ["PostgreSQL"]

    def test_scenario_without_valid_evidence_is_rejected(self):
        scenario = ComparisonScenario(
            scenario="Applications requiring advanced indexing",
            suitable_subjects=["PostgreSQL"],
            rationale=(
                "This scenario has no verifiable supporting evidence."
            ),
            related_source_ids=["source_a"],
            evidence=[
                make_evidence(
                    "source_a",
                    "Fabricated quotation not present in source content.",
                )
            ],
        )

        result = comparison_engine._validate_scenarios(
            [scenario],
            {"postgresql"},
            get_original_contents(),
        )

        assert result == []

    def test_empty_sources_skip_llm(self, monkeypatch):
        def fail_if_called():
            pytest.fail("LLM should not be called without source summaries.")

        monkeypatch.setattr(
            comparison_engine,
            "_get_llm",
            fail_if_called,
        )

        result = comparison_engine.analyze_comparison(
            {
                "topic": "PostgreSQL vs MySQL",
                "source_summaries": [],
            }
        )

        assert result["subjects"] == []
        assert result["criteria"] == []
        assert result["comparison_confidence"] == "insufficient"
        assert result["progress"] == 95

    def test_agent_rejects_comparison_with_only_one_valid_subject(
        self,
        monkeypatch,
    ):
        analysis = make_valid_analysis()

        analysis.subjects = [
            make_subject("PostgreSQL", "source_a")
        ]

        fake_llm = FakeLLM(analysis)

        monkeypatch.setattr(
            comparison_engine,
            "_get_llm",
            lambda: fake_llm,
        )

        result = comparison_engine.analyze_comparison(
            make_state()
        )

        assert result["subjects"] == []
        assert result["criteria"] == []
        assert result["subject_count"] == 0
        assert result["comparison_confidence"] == "insufficient"

    def test_agent_returns_valid_comparison(self, monkeypatch):
        fake_llm = FakeLLM(make_valid_analysis())

        monkeypatch.setattr(
            comparison_engine,
            "_get_llm",
            lambda: fake_llm,
        )

        state = make_state()
        original_findings = list(state["findings"])
        original_verified_findings = list(
            state["verified_findings"]
        )

        result = comparison_engine.analyze_comparison(state)

        assert result["subject_count"] == 2
        assert result["criterion_count"] == 1
        assert len(result["subjects"]) == 2
        assert len(result["criteria"]) == 1
        assert len(result["best_fit_scenarios"]) == 1

        assert result["progress"] == 95
        assert result["current_stage"] == "comparison_analysis_completed"

        assert state["findings"] == original_findings
        assert state["verified_findings"] == original_verified_findings

        assert fake_llm.structured_llm.prompt is not None
        assert "PostgreSQL vs MySQL" in fake_llm.structured_llm.prompt

    def test_missing_topic_raises_error(self):
        with pytest.raises(
            ValueError,
            match="Research topic is required",
        ):
            comparison_engine.analyze_comparison(
                {
                    "source_summaries": [],
                }
            )
