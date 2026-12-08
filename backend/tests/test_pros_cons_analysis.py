
import re

from app.agents.pros_cons_analyzer import analyze_pros_and_cons


def normalize_text(value: str) -> str:
    """Normalize whitespace and case for quotation comparison."""
    return re.sub(r"\s+", " ", value).strip().casefold()


def test_pros_cons_analysis_with_groq():
    """
    Test the Pros and Cons Agent using one real Groq API call.

    The supplied research content is synthetic test data,
    not a claim about actual clinical research.
    """

    topic = "Caffeine consumption and cardiovascular health"

    source_content = """
    Synthetic research source for automated integration testing.

    The hypothetical study reports that moderate caffeine consumption
    between 100 and 200 mg per day was associated with improved
    alertness and attention among the adult participants studied.
    The researchers observed that these effects were more consistent
    among participants who consumed caffeine regularly.

    The same hypothetical study reports that caffeine consumption
    above 400 mg per day was associated with increased reports of
    palpitations and temporary increases in blood pressure among
    some participants.

    The study was observational and had a relatively short follow-up
    period. Its findings do not establish that caffeine directly
    caused the reported cardiovascular outcomes.

    The study included adults only, so its results cannot automatically
    be generalized to children or adolescents.
    """

    state = {
        "topic": topic,
        "output_language": "english",
        "source_summaries": [
            {
                "source_id": "synthetic_caffeine_source_001",
                "title": "Synthetic Caffeine Research Source",
                "url": "https://example.com/synthetic-caffeine-study",
                "summary": (
                    "A hypothetical observational study describing "
                    "potential benefits of moderate caffeine intake "
                    "and possible cardiovascular risks associated "
                    "with high caffeine intake."
                ),
                "key_points": [
                    "Moderate caffeine intake was associated with improved alertness.",
                    "High caffeine intake was associated with palpitations.",
                    "High caffeine intake was associated with temporary blood pressure increases.",
                ],
                "important_claims": [
                    "Moderate intake was associated with improved attention.",
                    "Consumption above 400 mg per day was associated with cardiovascular symptoms.",
                ],
                "evidence_quotes": [
                    (
                        "moderate caffeine consumption between 100 and "
                        "200 mg per day was associated with improved "
                        "alertness and attention"
                    ),
                    (
                        "caffeine consumption above 400 mg per day "
                        "was associated with increased reports of "
                        "palpitations"
                    ),
                ],
                "limitations": [
                    "Observational study design",
                    "Relatively short follow-up period",
                    "Adult participants only",
                ],
                "credibility_score": 0.75,
                "source_category": "research",
                "extracted_content": source_content,
            }
        ],
        "verified_findings": [
            {
                "finding": (
                    "Moderate caffeine consumption was associated "
                    "with improved alertness and attention."
                ),
                "explanation": (
                    "The hypothetical study reported this association "
                    "among its adult participants."
                ),
                "verification_status": "verified",
                "verification_explanation": (
                    "The finding is supported by the supplied source."
                ),
                "verified_source_ids": [
                    "synthetic_caffeine_source_001"
                ],
                "unsupported_source_ids": [],
                "verification_confidence": "high",
            }
        ],
        "findings": [
            {
                "finding": (
                    "High caffeine consumption may be associated "
                    "with cardiovascular symptoms."
                ),
                "explanation": (
                    "The supplied study reports an association "
                    "between intake above 400 mg per day and "
                    "some cardiovascular symptoms."
                ),
                "verification_status": "partially_supported",
                "verification_explanation": (
                    "The association is reported, but causation "
                    "is not established."
                ),
                "verified_source_ids": [
                    "synthetic_caffeine_source_001"
                ],
                "unsupported_source_ids": [],
                "verification_confidence": "moderate",
            }
        ],
        "contradictions": [],
        "common_themes": [
            "Caffeine intake level",
            "Potential benefits",
            "Potential cardiovascular risks",
        ],
    }

    original_content = {
        "synthetic_caffeine_source_001": source_content
    }

    result = analyze_pros_and_cons(state)

    # Validate the overall result structure.
    required_keys = {
        "pros",
        "cons",
        "limitations",
        "overall_assessment",
        "assessment_confidence",
        "pros_count",
        "cons_count",
        "progress",
        "current_stage",
    }

    assert required_keys.issubset(result.keys())

    # Validate topic-related completion metadata.
    assert result["progress"] == 90
    assert result["current_stage"] == "pros_cons_analysis_completed"

    # Validate counts.
    assert result["pros_count"] == len(result["pros"])
    assert result["cons_count"] == len(result["cons"])

    assert isinstance(result["pros"], list)
    assert isinstance(result["cons"], list)
    assert isinstance(result["limitations"], list)
    assert isinstance(result["overall_assessment"], str)

    assert result["assessment_confidence"] in {
        "strong",
        "moderate",
        "limited",
        "insufficient",
    }

    # Validate all returned pros and cons.
    all_items = result["pros"] + result["cons"]

    for item in all_items:
        assert item["title"]
        assert item["explanation"]

        assert item["evidence_strength"] in {
            "strong",
            "moderate",
            "limited",
            "insufficient",
        }

        assert item["related_source_ids"]
        assert item["evidence"]

        for source_id in item["related_source_ids"]:
            assert source_id in original_content

        for evidence in item["evidence"]:
            source_id = evidence["source_id"]

            assert source_id in original_content
            assert source_id in item["related_source_ids"]

            normalized_quote = normalize_text(evidence["quote"])
            normalized_source = normalize_text(
                original_content[source_id]
            )

            assert len(normalized_quote) >= 10
            assert normalized_quote in normalized_source

    # Ensure the original graph state was not modified.
    assert len(state["verified_findings"]) == 1
    assert len(state["findings"]) == 1

    print("\nPros and Cons Groq Integration Test: PASSED")
    print("Pros:", result["pros_count"])
    print("Cons:", result["cons_count"])
    print("Limitations:", len(result["limitations"]))
    print("Assessment confidence:", result["assessment_confidence"])
    print("Progress:", result["progress"])
