
import unittest

from app.agents.research_gap_detector import (
    _is_exact_evidence,
    _prepare_source_summaries,
    _validate_gap_items,
    _validate_recommendations,
    detect_research_gaps_in_sources,
)
from app.schemas.research_gap import (
    FutureResearchRecommendation,
    GapEvidence,
    ResearchGapItem,
)


class ResearchGapValidationTests(unittest.TestCase):

    def setUp(self):
        self.source_id = "source-001"

        self.original_content = (
            "Longitudinal studies are limited in the available "
            "literature, particularly among diverse populations."
        )

        self.original_contents = {
            self.source_id: self.original_content,
        }

        self.valid_source_ids = {
            self.source_id,
        }

    def test_empty_sources_skip_llm(self):
        result = detect_research_gaps_in_sources(
            {
                "topic": "Research gap detection testing",
                "source_summaries": [],
            }
        )

        self.assertEqual(
            result["research_gap_count"],
            0,
        )

        self.assertEqual(
            result["unanswered_questions"],
            [],
        )

        self.assertEqual(
            result["progress"],
            85,
        )

        self.assertEqual(
            result["current_stage"],
            "research_gap_detection_completed",
        )

    def test_exact_evidence_validation(self):
        quote = (
            "Longitudinal studies are limited in the available literature"
        )

        self.assertTrue(
            _is_exact_evidence(
                quote,
                self.original_content,
            )
        )

    def test_evidence_validation_ignores_case_and_whitespace(self):
        quote = (
            "LONGITUDINAL   STUDIES are LIMITED "
            "in the available literature"
        )

        self.assertTrue(
            _is_exact_evidence(
                quote,
                self.original_content,
            )
        )

    def test_valid_observed_gap_is_preserved(self):
        item = ResearchGapItem(
            title="Limited longitudinal studies",
            description=(
                "The available literature has limited "
                "longitudinal research."
            ),
            reason=(
                "Long-term outcomes are not adequately represented."
            ),
            certainty="observed_in_available_sources",
            related_source_ids=[
                self.source_id,
            ],
            evidence=[
                GapEvidence(
                    source_id=self.source_id,
                    quote=(
                        "Longitudinal studies are limited in the available "
                        "literature"
                    ),
                ),
            ],
        )

        result = _validate_gap_items(
            [item],
            self.valid_source_ids,
            self.original_contents,
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["certainty"],
            "observed_in_available_sources",
        )

        self.assertEqual(
            len(result[0]["evidence"]),
            1,
        )

    def test_fabricated_evidence_is_removed(self):
        item = ResearchGapItem(
            title="Missing randomized trials",
            description=(
                "The available sources may have limited "
                "randomized trials."
            ),
            reason=(
                "The supplied material does not establish "
                "the availability of randomized trials."
            ),
            certainty="observed_in_available_sources",
            related_source_ids=[
                self.source_id,
            ],
            evidence=[
                GapEvidence(
                    source_id=self.source_id,
                    quote=(
                        "All randomized clinical trials were unsuccessful."
                    ),
                ),
            ],
        )

        result = _validate_gap_items(
            [item],
            self.valid_source_ids,
            self.original_contents,
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["evidence"],
            [],
        )

        self.assertEqual(
            result[0]["certainty"],
            "possible_gap",
        )

    def test_unknown_source_id_rejects_gap(self):
        item = ResearchGapItem(
            title="Unknown source gap",
            description=(
                "This gap references a source that does not exist."
            ),
            reason=(
                "The referenced source is not part of the collection."
            ),
            related_source_ids=[
                "unknown-source-999",
            ],
        )

        result = _validate_gap_items(
            [item],
            self.valid_source_ids,
            self.original_contents,
        )

        self.assertEqual(result, [])

    def test_gap_without_evidence_is_not_confirmed(self):
        item = ResearchGapItem(
            title="Potential population gap",
            description=(
                "A population may be underrepresented in the sources."
            ),
            reason=(
                "The available summaries do not establish this conclusively."
            ),
            certainty="observed_in_available_sources",
        )

        result = _validate_gap_items(
            [item],
            self.valid_source_ids,
            self.original_contents,
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["certainty"],
            "possible_gap",
        )

    def test_source_summary_preserves_original_content(self):
        sources = [
            {
                "source_id": self.source_id,
                "summary": "A short source summary.",
                "key_points": ["Point one"],
                "important_claims": ["Claim one"],
                "evidence_quotes": [
                    "Longitudinal studies are limited."
                ],
                "limitations": ["Limited population coverage"],
                "extracted_content": self.original_content,
            }
        ]

        prepared, original_contents = _prepare_source_summaries(
            sources
        )

        self.assertEqual(len(prepared), 1)

        self.assertEqual(
            original_contents[self.source_id],
            self.original_content,
        )

        self.assertNotIn(
            "extracted_content",
            prepared[0],
        )

    def test_recommendations_only_reference_validated_gaps(self):
        recommendations = [
            FutureResearchRecommendation(
                recommendation=(
                    "Conduct longitudinal studies across diverse populations."
                ),
                rationale=(
                    "This may address limited long-term evidence."
                ),
                related_gap_titles=[
                    "Limited longitudinal studies",
                    "Unknown gap",
                ],
            )
        ]

        result = _validate_recommendations(
            recommendations,
            {"Limited longitudinal studies"},
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0]["related_gap_titles"],
            ["Limited longitudinal studies"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
