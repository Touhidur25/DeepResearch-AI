
from app.agents.analyzer import (
    _build_global_summaries,
    _get_llm,
    _validate_contradiction_evidence,
    _validate_source_ids,
)
from app.prompts.source_analysis import GLOBAL_CONTRADICTION_PROMPT
from app.schemas.source_analysis import ContradictionAnalysis


def main():
    topic = (
        "How does caffeine consumption affect blood pressure?"
    )

    research_questions = [
        "How does caffeine dosage affect blood pressure?",
        "Do acute and long-term caffeine effects differ?",
    ]

    # Synthetic sources with exact evidence quotations.
    # These are deliberately chosen to represent different
    # caffeine dosage contexts.

    source_summaries = [
        {
            "source_id": "test-source-high-dose",
            "title": "High-dose caffeine and blood pressure",
            "summary": (
                "This source reports increased blood pressure "
                "among people consuming high amounts of caffeine."
            ),
            "important_claims": [
                "High caffeine intake above 400 mg per day "
                "may increase blood pressure."
            ],
            "key_points": [
                "The source discusses high caffeine exposure."
            ],
            "evidence_quotes": [
                (
                    "Daily caffeine consumption above 400 mg "
                    "was associated with increased blood pressure."
                )
            ],
            "extracted_content": (
                "Daily caffeine consumption above 400 mg "
                "was associated with increased blood pressure."
            ),
        },
        {
            "source_id": "test-source-moderate-dose",
            "title": "Moderate caffeine and blood pressure",
            "summary": (
                "This source reports no significant blood "
                "pressure increase with moderate caffeine intake."
            ),
            "important_claims": [
                "Moderate caffeine consumption between "
                "100 and 200 mg per day showed no significant "
                "increase in blood pressure."
            ],
            "key_points": [
                "The source discusses moderate caffeine exposure."
            ],
            "evidence_quotes": [
                (
                    "Moderate caffeine consumption between "
                    "100 and 200 mg per day showed no significant "
                    "increase in blood pressure."
                )
            ],
            "extracted_content": (
                "Moderate caffeine consumption between "
                "100 and 200 mg per day showed no significant "
                "increase in blood pressure."
            ),
        },
    ]

    # Use the same compaction logic as production analyzer.
    global_summaries = _build_global_summaries(
        source_summaries
    )

    summary_map = {
        item["source_id"]: item
        for item in source_summaries
    }

    # Exactly one Groq LLM call.
    llm = _get_llm()

    contradiction_chain = (
        GLOBAL_CONTRADICTION_PROMPT
        | llm.with_structured_output(
            ContradictionAnalysis,
            method="json_mode",
        )
    )

    print("Running focused contradiction classification test...")
    print("LLM calls: 1")
    print("Sources: 2")
    print()

    result = contradiction_chain.invoke(
        {
            "topic": topic,
            "research_questions": research_questions,
            "source_summaries": global_summaries,
        }
    )

    print(
        "Model contradictions:",
        len(result.contradictions),
    )

    valid_contradictions = []

    all_source_ids = set(summary_map)

    for raw_contradiction in result.contradictions:
        contradiction = raw_contradiction.model_dump()

        _validate_source_ids(
            contradiction["position_a_source_ids"],
            all_source_ids,
        )

        _validate_source_ids(
            contradiction["position_b_source_ids"],
            all_source_ids,
        )

        validated = _validate_contradiction_evidence(
            contradiction,
            summary_map,
        )

        if validated:
            valid_contradictions.append(validated)

    print(
        "Evidence-validated contradictions:",
        len(valid_contradictions),
    )
    print()

    for index, contradiction in enumerate(
        valid_contradictions,
        start=1,
    ):
        print(f"Contradiction #{index}")
        print("-" * 50)

        print("Topic:", contradiction["topic"])

        print(
            "Classification:",
            contradiction["classification"],
        )

        print(
            "Classification reason:",
            contradiction["classification_reason"],
        )

        print(
            "Position A:",
            contradiction["position_a"],
        )

        print(
            "Position B:",
            contradiction["position_b"],
        )

        print(
            "Explanation:",
            contradiction["explanation"],
        )

        print(
            "Position A source IDs:",
            contradiction["position_a_source_ids"],
        )

        print(
            "Position B source IDs:",
            contradiction["position_b_source_ids"],
        )

        print()

    print("Focused contradiction test completed.")


if __name__ == "__main__":
    main()
