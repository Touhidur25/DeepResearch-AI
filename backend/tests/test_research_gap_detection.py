
import json
import unittest

from app.agents.research_gap_detector import (
    detect_research_gaps_in_sources,
)


class ResearchGapDetectionTests(unittest.TestCase):

    def test_research_gap_detection_with_groq(self):
        source_id = "gap-test-source-001"

        extracted_content = (
            "Several studies have examined short-term caffeine "
            "consumption and cardiovascular responses. Most available "
            "studies focus on healthy adults. Long-term effects among "
            "older adults with existing cardiovascular conditions "
            "remain insufficiently investigated. Many studies also "
            "use short observation periods, limiting conclusions "
            "about long-term outcomes."
        )

        state = {
            "topic": (
                "Effects of caffeine consumption on "
                "long-term cardiovascular health"
            ),
            "output_language": "english",
            "research_questions": [
                "What are the long-term cardiovascular effects of caffeine?",
                "How does caffeine affect older adults with cardiovascular conditions?",
            ],
            "source_summaries": [
                {
                    "source_id": source_id,
                    "summary": (
                        "Available studies mainly examine short-term "
                        "caffeine consumption in healthy adults."
                    ),
                    "key_points": [
                        "Most studies focus on healthy adults.",
                        "Long-term outcomes remain insufficiently investigated.",
                    ],
                    "important_claims": [
                        "Short observation periods limit conclusions "
                        "about long-term outcomes."
                    ],
                    "evidence_quotes": [
                        (
                            "Long-term effects among older adults with "
                            "existing cardiovascular conditions remain "
                            "insufficiently investigated."
                        ),
                        (
                            "Many studies also use short observation "
                            "periods, limiting conclusions about "
                            "long-term outcomes."
                        ),
                    ],
                    "limitations": [
                        "Limited investigation of older adults.",
                        "Short observation periods.",
                    ],
                    "extracted_content": extracted_content,
                }
            ],
            "findings": [
                {
                    "finding": (
                        "Most available studies focus on short-term "
                        "caffeine consumption in healthy adults."
                    ),
                    "explanation": (
                        "The supplied source describes a focus on "
                        "short-term studies."
                    ),
                    "verification_status": "verified",
                    "verification_explanation": (
                        "Supported by the supplied source."
                    ),
                    "verified_source_ids": [source_id],
                    "unsupported_source_ids": [],
                    "verification_confidence": "high",
                }
            ],
            "contradictions": [],
            "common_themes": [
                "Short-term caffeine research",
                "Limited long-term evidence",
            ],
        }

        result = detect_research_gaps_in_sources(state)

        self.assertEqual(
            result["current_stage"],
            "research_gap_detection_completed",
        )

        self.assertEqual(
            result["progress"],
            85,
        )

        self.assertGreaterEqual(
            result["research_gap_count"],
            0,
        )

        categories = [
            "unanswered_questions",
            "evidence_gaps",
            "understudied_areas",
            "methodological_gaps",
            "future_research_recommendations",
        ]

        for category in categories:
            self.assertIsInstance(
                result[category],
                list,
            )

        print("\nResearch Gap Detection Results")
        print("=" * 50)

        print(
            "Unanswered Questions:",
            len(result["unanswered_questions"]),
        )

        print(
            "Evidence Gaps:",
            len(result["evidence_gaps"]),
        )

        print(
            "Understudied Areas:",
            len(result["understudied_areas"]),
        )

        print(
            "Methodological Gaps:",
            len(result["methodological_gaps"]),
        )

        print(
            "Future Research Recommendations:",
            len(result["future_research_recommendations"]),
        )

        print(
            "Total Research Gaps:",
            result["research_gap_count"],
        )

        print(
            "Current Stage:",
            result["current_stage"],
        )

        print("\nComplete Result:")
        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
