
import unittest
from unittest.mock import patch

from app.agents.pros_cons_analyzer import (
    _build_empty_result,
    _prepare_findings,
    _prepare_source_summaries,
    _validate_items,
    _validate_pros_cons_item,
    analyze_pros_and_cons,
)
from app.schemas.pros_cons import ProsConsItem


class ProsConsValidationTests(unittest.TestCase):

    def setUp(self):
        self.original_contents = {
            "source-001": (
                "Moderate caffeine consumption may be associated "
                "with certain cardiovascular benefits in adults."
            ),
            "source-002": (
                "High caffeine intake may increase blood pressure "
                "in some individuals under certain conditions."
            ),
        }

    def create_item(
        self,
        source_id="source-001",
        quote=(
            "Moderate caffeine consumption may be associated "
            "with certain cardiovascular benefits in adults."
        ),
        related_source_ids=None,
    ):
        if related_source_ids is None:
            related_source_ids = [source_id]

        return ProsConsItem(
            title="Potential cardiovascular benefit",
            explanation=(
                "Moderate caffeine consumption may have "
                "potential cardiovascular benefits."
            ),
            evidence_strength="moderate",
            context="Applies to moderate consumption in adults.",
            related_source_ids=related_source_ids,
            evidence=[
                {
                    "source_id": source_id,
                    "quote": quote,
                }
            ],
        )

    def test_valid_evidence_is_accepted(self):
        item = self.create_item()

        result = _validate_pros_cons_item(
            item,
            self.original_contents,
        )

        self.assertIsNotNone(result)
        self.assertEqual(
            result["related_source_ids"],
            ["source-001"],
        )
        self.assertEqual(len(result["evidence"]), 1)

    def test_case_and_whitespace_differences_are_accepted(self):
        item = self.create_item(
            quote=(
                "  MODERATE   CAFFEINE consumption MAY be associated "
                "with certain cardiovascular benefits in adults.  "
            )
        )

        result = _validate_pros_cons_item(
            item,
            self.original_contents,
        )

        self.assertIsNotNone(result)

    def test_fabricated_evidence_is_rejected(self):
        item = self.create_item(
            quote=(
                "Caffeine completely prevents all cardiovascular "
                "diseases in every adult."
            )
        )

        result = _validate_pros_cons_item(
            item,
            self.original_contents,
        )

        self.assertIsNone(result)

    def test_unknown_source_id_is_rejected(self):
        item = self.create_item(
            source_id="unknown-source",
            quote="This is an example of sufficiently long evidence.",
        )

        result = _validate_pros_cons_item(
            item,
            self.original_contents,
        )

        self.assertIsNone(result)

    def test_unknown_related_source_id_is_rejected(self):
        item = self.create_item(
            related_source_ids=[
                "source-001",
                "unknown-source",
            ]
        )

        result = _validate_pros_cons_item(
            item,
            self.original_contents,
        )

        self.assertIsNone(result)

    def test_item_without_evidence_is_rejected(self):
        item = ProsConsItem(
            title="Unsupported advantage",
            explanation=(
                "This advantage has no supporting evidence "
                "in the available research sources."
            ),
            evidence_strength="insufficient",
            related_source_ids=["source-001"],
            evidence=[],
        )

        result = _validate_pros_cons_item(
            item,
            self.original_contents,
        )

        self.assertIsNone(result)

    def test_empty_source_content_rejects_evidence(self):
        item = self.create_item()

        result = _validate_pros_cons_item(
            item,
            {"source-001": ""},
        )

        self.assertIsNone(result)

    def test_only_valid_evidence_is_preserved(self):
        item = ProsConsItem(
            title="Potential cardiovascular effect",
            explanation=(
                "The available sources describe a possible "
                "cardiovascular effect of caffeine."
            ),
            evidence_strength="moderate",
            related_source_ids=[
                "source-001",
                "source-002",
            ],
            evidence=[
                {
                    "source_id": "source-001",
                    "quote": (
                        "Moderate caffeine consumption may be "
                        "associated with certain cardiovascular "
                        "benefits in adults."
                    ),
                },
                {
                    "source_id": "source-002",
                    "quote": (
                        "This fabricated quotation does not exist "
                        "in the original source content."
                    ),
                },
            ],
        )

        result = _validate_pros_cons_item(
            item,
            self.original_contents,
        )

        self.assertIsNotNone(result)
        self.assertEqual(
            result["related_source_ids"],
            ["source-001"],
        )
        self.assertEqual(len(result["evidence"]), 1)

    def test_multiple_valid_items_are_preserved(self):
        first = self.create_item()

        second = self.create_item(
            source_id="source-002",
            quote=(
                "High caffeine intake may increase blood pressure "
                "in some individuals under certain conditions."
            ),
        )

        results = _validate_items(
            [first, second],
            self.original_contents,
        )

        self.assertEqual(len(results), 2)

    def test_empty_sources_skip_llm(self):
        state = {
            "topic": "Caffeine and cardiovascular health",
            "source_summaries": [],
        }

        with patch(
            "app.agents.pros_cons_analyzer._get_llm"
        ) as mock_llm:
            result = analyze_pros_and_cons(state)

        mock_llm.assert_not_called()

        self.assertEqual(result["pros"], [])
        self.assertEqual(result["cons"], [])
        self.assertEqual(result["pros_count"], 0)
        self.assertEqual(result["cons_count"], 0)
        self.assertEqual(
            result["current_stage"],
            "pros_cons_analysis_completed",
        )

    def test_empty_result_has_insufficient_confidence(self):
        result = _build_empty_result(
            "Caffeine and cardiovascular health"
        )

        self.assertEqual(
            result["assessment_confidence"],
            "insufficient",
        )

    def test_source_summaries_preserve_original_content(self):
        sources = [
            {
                "source_id": "source-001",
                "summary": "A short source summary.",
                "extracted_content": (
                    "Original extracted source content."
                ),
            }
        ]

        prepared, original_contents = (
            _prepare_source_summaries(sources)
        )

        self.assertEqual(len(prepared), 1)

        self.assertEqual(
            original_contents["source-001"],
            "Original extracted source content.",
        )

    def test_unsupported_findings_are_excluded(self):
        findings = [
            {
                "finding": "A supported finding.",
                "verification_status": "verified",
            },
            {
                "finding": "An unsupported finding.",
                "verification_status": "unsupported",
            },
        ]

        prepared = _prepare_findings(findings)

        self.assertEqual(len(prepared), 1)
        self.assertEqual(
            prepared[0]["verification_status"],
            "verified",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
