
from app.agents.evidence_confidence_analyzer import (
    _build_empty_result,
    _calibrate_confidence,
    _fallback_evidence_strength,
    _find_related_contradictions,
    _get_source_domain,
    _prepare_finding,
    analyze_evidence_confidence,
)


class TestEvidenceConfidenceValidation:

    def test_verified_finding_with_exact_evidence(self):
        source_map = {
            "source-1": {
                "extracted_content": (
                    "PostgreSQL supports advanced indexing "
                    "features for database queries."
                ),
            },
        }

        finding = {
            "finding": "PostgreSQL supports advanced indexing.",
            "explanation": "The source describes indexing features.",
            "verification_status": "verified",
            "verified_source_ids": ["source-1"],
            "evidence": [
                {
                    "source_id": "source-1",
                    "quote": (
                        "PostgreSQL supports advanced indexing "
                        "features for database queries."
                    ),
                },
            ],
        }

        result = _prepare_finding(finding, source_map)

        assert result["verification_status"] == "verified"
        assert result["verified_source_ids"] == ["source-1"]
        assert len(result["evidence"]) == 1

    def test_fabricated_evidence_is_rejected(self):
        source_map = {
            "source-1": {
                "extracted_content": (
                    "PostgreSQL supports advanced indexing."
                ),
            },
        }

        finding = {
            "finding": "PostgreSQL supports advanced indexing.",
            "verification_status": "verified",
            "verified_source_ids": ["source-1"],
            "evidence": [
                {
                    "source_id": "source-1",
                    "quote": (
                        "PostgreSQL is always faster than MySQL."
                    ),
                },
            ],
        }

        result = _prepare_finding(finding, source_map)

        assert result["verified_source_ids"] == []
        assert result["evidence"] == []

    def test_partially_supported_finding_keeps_valid_evidence(self):
        source_map = {
            "source-1": {
                "extracted_content": (
                    "PostgreSQL supports advanced indexing "
                    "features for database queries."
                ),
            },
        }

        finding = {
            "finding": "PostgreSQL supports advanced indexing.",
            "verification_status": "partially_supported",
            "verified_source_ids": ["source-1"],
            "unsupported_source_ids": ["source-2"],
            "evidence": [
                {
                    "source_id": "source-1",
                    "quote": (
                        "PostgreSQL supports advanced indexing "
                        "features for database queries."
                    ),
                },
            ],
        }

        result = _prepare_finding(finding, source_map)

        assert result["verification_status"] == "partially_supported"
        assert result["verified_source_ids"] == ["source-1"]
        assert len(result["evidence"]) == 1

    def test_conflicting_finding_keeps_valid_supporting_evidence(self):
        source_map = {
            "source-1": {
                "extracted_content": (
                    "PostgreSQL supports advanced indexing "
                    "features for database queries."
                ),
            },
        }

        finding = {
            "finding": "PostgreSQL is faster than MySQL.",
            "verification_status": "conflicting",
            "verified_source_ids": ["source-1"],
            "unsupported_source_ids": ["source-2"],
            "evidence": [
                {
                    "source_id": "source-1",
                    "quote": (
                        "PostgreSQL supports advanced indexing "
                        "features for database queries."
                    ),
                },
            ],
        }

        result = _prepare_finding(finding, source_map)

        assert result["verification_status"] == "conflicting"
        assert result["verified_source_ids"] == ["source-1"]
        assert len(result["evidence"]) == 1

    def test_unsupported_finding_cannot_use_evidence(self):
        source_map = {
            "source-1": {
                "extracted_content": (
                    "PostgreSQL supports advanced indexing."
                ),
            },
        }

        finding = {
            "finding": "PostgreSQL supports advanced indexing.",
            "verification_status": "unsupported",
            "verified_source_ids": ["source-1"],
            "evidence": [
                {
                    "source_id": "source-1",
                    "quote": (
                        "PostgreSQL supports advanced indexing."
                    ),
                },
            ],
        }

        result = _prepare_finding(finding, source_map)

        assert result["verified_source_ids"] == []
        assert result["evidence"] == []

    def test_unknown_source_evidence_is_rejected(self):
        source_map = {}

        finding = {
            "finding": "A research finding.",
            "verification_status": "verified",
            "verified_source_ids": ["unknown-source"],
            "evidence": [
                {
                    "source_id": "unknown-source",
                    "quote": "This evidence is not available anywhere.",
                },
            ],
        }

        result = _prepare_finding(finding, source_map)

        assert result["verified_source_ids"] == []
        assert result["evidence"] == []

    def test_source_domain_normalization(self):
        source = {
            "url": "https://www.example.com/research/article",
        }

        assert _get_source_domain(source) == "example.com"

    def test_invalid_source_url_returns_empty_domain(self):
        source = {
            "url": "",
        }

        assert _get_source_domain(source) == ""

    def test_confidence_calibration_with_strong_multiple_sources(self):
        source_ids = [
            "source-1",
            "source-2",
            "source-3",
            "source-4",
        ]

        source_quality = [
            {
                "source_id": "source-1",
                "domain": "alpha.com",
                "quality_score": 0.8,
            },
            {
                "source_id": "source-2",
                "domain": "beta.com",
                "quality_score": 0.8,
            },
            {
                "source_id": "source-3",
                "domain": "gamma.com",
                "quality_score": 0.8,
            },
            {
                "source_id": "source-4",
                "domain": "delta.com",
                "quality_score": 0.8,
            },
        ]

        score, level = _calibrate_confidence(
            verification_status="verified",
            source_ids=source_ids,
            source_quality=source_quality,
            related_contradictions=[],
        )

        assert score == 86
        assert level == "very_high"

    def test_partial_confidence_is_capped_at_moderate(self):
        source_quality = [
            {
                "source_id": "source-1",
                "domain": "alpha.com",
                "quality_score": 0.9,
            },
            {
                "source_id": "source-2",
                "domain": "beta.com",
                "quality_score": 0.9,
            },
            {
                "source_id": "source-3",
                "domain": "gamma.com",
                "quality_score": 0.9,
            },
            {
                "source_id": "source-4",
                "domain": "delta.com",
                "quality_score": 0.9,
            },
        ]

        score, level = _calibrate_confidence(
            verification_status="partially_supported",
            source_ids=[
                "source-1",
                "source-2",
                "source-3",
                "source-4",
            ],
            source_quality=source_quality,
            related_contradictions=[],
        )

        assert score == 59
        assert level == "moderate"

    def test_conflicting_confidence_is_capped_at_low(self):
        source_quality = [
            {
                "source_id": "source-1",
                "domain": "alpha.com",
                "quality_score": 0.9,
            },
            {
                "source_id": "source-2",
                "domain": "beta.com",
                "quality_score": 0.9,
            },
            {
                "source_id": "source-3",
                "domain": "gamma.com",
                "quality_score": 0.9,
            },
        ]

        score, level = _calibrate_confidence(
            verification_status="conflicting",
            source_ids=[
                "source-1",
                "source-2",
                "source-3",
            ],
            source_quality=source_quality,
            related_contradictions=[],
        )

        assert score == 39
        assert level == "very_low"

    def test_confidence_calibration_without_verified_status(self):
        score, level = _calibrate_confidence(
            verification_status="unsupported",
            source_ids=["source-1", "source-2"],
            source_quality=[],
            related_contradictions=[],
        )

        assert score == 0
        assert level == "insufficient"

    def test_direct_contradiction_reduces_confidence(self):
        source_quality = [
            {
                "source_id": "source-1",
                "quality_score": 0.5,
            },
        ]

        contradictions = [
            {
                "topic": "Database performance",
                "classification": "direct_contradiction",
                "source_ids": ["source-1", "source-2"],
            },
        ]

        score, level = _calibrate_confidence(
            verification_status="verified",
            source_ids=["source-1"],
            source_quality=source_quality,
            related_contradictions=contradictions,
        )

        assert score == 35
        assert level == "very_low"

    def test_related_contradiction_detection(self):
        contradictions = [
            {
                "topic": "Database performance",
                "classification": "direct_contradiction",
                "classification_reason": "Sources disagree.",
                "position_a_source_ids": ["source-1"],
                "position_b_source_ids": ["source-2"],
            },
            {
                "topic": "Unrelated topic",
                "classification": "contextual_difference",
                "classification_reason": "Different conditions.",
                "position_a_source_ids": ["source-3"],
                "position_b_source_ids": ["source-4"],
            },
        ]

        result = _find_related_contradictions(
            {"source-1"},
            contradictions,
        )

        assert len(result) == 1
        assert result[0]["topic"] == "Database performance"

    def test_fallback_evidence_strength(self):
        assert _fallback_evidence_strength(
            0,
            [],
        ) == "insufficient"

        assert _fallback_evidence_strength(
            1,
            [],
        ) == "limited"

        assert _fallback_evidence_strength(
            2,
            [],
        ) == "moderate"

        assert _fallback_evidence_strength(
            3,
            [
                {"quality_score": 0.8},
                {"quality_score": 0.8},
                {"quality_score": 0.8},
            ],
        ) == "strong"

    def test_empty_result_structure(self):
        result = _build_empty_result(
            "No findings available."
        )

        assert result["finding_confidence_assessments"] == []
        assert result["overall_confidence"] == "insufficient"
        assert result["confidence_assessment_count"] == 0
        assert result["progress"] == 100
        assert (
            result["current_stage"]
            == "evidence_confidence_analysis_completed"
        )

    def test_analyzer_handles_no_findings_without_llm(self):
        result = analyze_evidence_confidence(
            {
                "topic": "Database comparison",
                "findings": [],
            }
        )

        assert result["finding_confidence_assessments"] == []
        assert result["overall_confidence"] == "insufficient"
        assert result["confidence_assessment_count"] == 0
