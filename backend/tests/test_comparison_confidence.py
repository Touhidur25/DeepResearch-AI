
import unittest

from app.agents.comparison_engine import (
    _calibrate_comparison_confidence,
)


class ComparisonConfidenceTests(unittest.TestCase):
    """Test deterministic comparison confidence calibration."""

    @staticmethod
    def _create_criterion(
        name: str,
        evaluations: list[tuple[str, str, list[str]]],
    ) -> dict:
        """Create a validated criterion fixture."""

        return {
            "name": name,
            "evaluations": [
                {
                    "subject_name": subject,
                    "evidence_strength": strength,
                    "evidence": [
                        {"source_id": source_id, "quote": "Valid evidence"}
                        for source_id in source_ids
                    ],
                }
                for subject, strength, source_ids in evaluations
            ],
        }

    def test_empty_criteria_returns_insufficient(self):
        result = _calibrate_comparison_confidence([])

        self.assertEqual(result, "insufficient")

    def test_criteria_without_evaluations_returns_insufficient(self):
        criteria = [
            {
                "name": "Performance",
                "evaluations": [],
            }
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "insufficient")

    def test_evaluations_without_evidence_return_insufficient(self):
        criteria = [
            {
                "name": "Performance",
                "evaluations": [
                    {
                        "subject_name": "PostgreSQL",
                        "evidence_strength": "strong",
                        "evidence": [],
                    },
                    {
                        "subject_name": "MySQL",
                        "evidence_strength": "strong",
                        "evidence": [],
                    },
                ],
            }
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "insufficient")

    def test_single_criterion_returns_limited(self):
        criteria = [
            self._create_criterion(
                "Performance",
                [
                    ("PostgreSQL", "strong", ["source-1"]),
                    ("MySQL", "strong", ["source-2"]),
                ],
            )
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "limited")

    def test_weak_evidence_returns_limited(self):
        criteria = [
            self._create_criterion(
                "Performance",
                [
                    ("PostgreSQL", "limited", ["source-1"]),
                    ("MySQL", "insufficient", ["source-2"]),
                ],
            ),
            self._create_criterion(
                "Scalability",
                [
                    ("PostgreSQL", "limited", ["source-2"]),
                    ("MySQL", "limited", ["source-3"]),
                ],
            ),
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "limited")

    def test_moderate_confidence(self):
        criteria = [
            self._create_criterion(
                "Performance",
                [
                    ("PostgreSQL", "moderate", ["source-1"]),
                    ("MySQL", "strong", ["source-2"]),
                ],
            ),
            self._create_criterion(
                "Scalability",
                [
                    ("PostgreSQL", "moderate", ["source-2"]),
                    ("MySQL", "moderate", ["source-3"]),
                ],
            ),
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "moderate")

    def test_strong_confidence(self):
        criteria = [
            self._create_criterion(
                "Performance",
                [
                    ("PostgreSQL", "strong", ["source-1"]),
                    ("MySQL", "strong", ["source-2"]),
                ],
            ),
            self._create_criterion(
                "Scalability",
                [
                    ("PostgreSQL", "strong", ["source-2"]),
                    ("MySQL", "strong", ["source-3"]),
                ],
            ),
            self._create_criterion(
                "Reliability",
                [
                    ("PostgreSQL", "strong", ["source-3"]),
                    ("MySQL", "strong", ["source-4"]),
                ],
            ),
            self._create_criterion(
                "Security",
                [
                    ("PostgreSQL", "strong", ["source-4"]),
                    ("MySQL", "strong", ["source-5"]),
                ],
            ),
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "strong")

    def test_insufficient_evaluations_prevent_strong_confidence(self):
        criteria = [
            self._create_criterion(
                "Performance",
                [
                    ("PostgreSQL", "strong", ["source-1"]),
                    ("MySQL", "strong", ["source-2"]),
                ],
            ),
            self._create_criterion(
                "Scalability",
                [
                    ("PostgreSQL", "strong", ["source-2"]),
                    ("MySQL", "strong", ["source-3"]),
                ],
            ),
            self._create_criterion(
                "Reliability",
                [
                    ("PostgreSQL", "strong", ["source-3"]),
                    ("MySQL", "limited", ["source-4"]),
                ],
            ),
            self._create_criterion(
                "Security",
                [
                    ("PostgreSQL", "limited", ["source-4"]),
                    ("MySQL", "limited", ["source-5"]),
                ],
            ),
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "moderate")

    def test_duplicate_source_ids_do_not_inflate_source_coverage(self):
        criteria = [
            self._create_criterion(
                "Performance",
                [
                    ("PostgreSQL", "strong", ["source-1"]),
                    ("MySQL", "strong", ["source-1"]),
                ],
            ),
            self._create_criterion(
                "Scalability",
                [
                    ("PostgreSQL", "strong", ["source-1"]),
                    ("MySQL", "strong", ["source-1"]),
                ],
            ),
        ]

        result = _calibrate_comparison_confidence(criteria)

        self.assertEqual(result, "limited")


if __name__ == "__main__":
    unittest.main()
