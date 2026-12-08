
from copy import deepcopy

from app.agents.analyzer import (
    CONTRADICTION_CLASSIFICATIONS,
    _validate_contradiction_evidence,
    _validate_source_ids,
)


SOURCE_MAP = {
    "source-a": {
        "source_id": "source-a",
        "extracted_content": (
            "High caffeine intake above 400 mg per day "
            "may increase blood pressure."
        ),
    },
    "source-b": {
        "source_id": "source-b",
        "extracted_content": (
            "Moderate caffeine consumption between "
            "100 and 200 mg per day showed no significant "
            "increase in blood pressure."
        ),
    },
}


def build_contradiction(
    classification: str = "direct_contradiction",
) -> dict:
    return {
        "topic": "Caffeine and blood pressure",
        "classification": classification,
        "classification_reason": (
            "The sources report different findings."
        ),
        "explanation": (
            "The findings are compared using their "
            "original source evidence."
        ),
        "position_a": (
            "High caffeine intake may increase blood pressure."
        ),
        "position_b": (
            "Moderate caffeine intake showed no significant "
            "increase in blood pressure."
        ),
        "position_a_source_ids": ["source-a"],
        "position_b_source_ids": ["source-b"],
        "position_a_evidence": [
            {
                "source_id": "source-a",
                "quote": (
                    "High caffeine intake above 400 mg per day "
                    "may increase blood pressure."
                ),
            }
        ],
        "position_b_evidence": [
            {
                "source_id": "source-b",
                "quote": (
                    "Moderate caffeine consumption between "
                    "100 and 200 mg per day showed no significant "
                    "increase in blood pressure."
                ),
            }
        ],
    }


def run_test(name: str, condition: bool) -> None:
    status = "PASSED" if condition else "FAILED"
    print(f"[{status}] {name}")

    if not condition:
        raise AssertionError(name)


def main() -> None:
    print("Running contradiction validation tests...\n")

    # Test 1: All supported classification labels.
    for classification in CONTRADICTION_CLASSIFICATIONS:
        contradiction = build_contradiction(classification)

        result = _validate_contradiction_evidence(
            contradiction,
            SOURCE_MAP,
        )

        run_test(
            f"Accept classification: {classification}",
            result is not None
            and result["classification"] == classification,
        )

    # Test 2: Reject unsupported classification.
    contradiction = build_contradiction()
    contradiction["classification"] = "uncertain"

    result = _validate_contradiction_evidence(
        contradiction,
        SOURCE_MAP,
    )

    run_test(
        "Reject unsupported classification",
        result is None,
    )

    # Test 3: Reject fabricated evidence.
    contradiction = build_contradiction()
    contradiction["position_a_evidence"][0]["quote"] = (
        "This fabricated quotation does not exist."
    )

    result = _validate_contradiction_evidence(
        contradiction,
        SOURCE_MAP,
    )

    run_test(
        "Reject fabricated evidence",
        result is None,
    )

    # Test 4: Reject missing evidence for a declared source.
    contradiction = build_contradiction()
    contradiction["position_a_source_ids"].append(
        "source-b"
    )

    result = _validate_contradiction_evidence(
        contradiction,
        SOURCE_MAP,
    )

    run_test(
        "Reject source without matching evidence",
        result is None,
    )

    # Test 5: Reject empty classification reason.
    contradiction = build_contradiction()
    contradiction["classification_reason"] = "   "

    result = _validate_contradiction_evidence(
        contradiction,
        SOURCE_MAP,
    )

    run_test(
        "Reject empty classification reason",
        result is None,
    )

    # Test 6: Reject unknown source IDs.
    unknown_id_rejected = False

    try:
        _validate_source_ids(
            ["unknown-source"],
            set(SOURCE_MAP),
        )
    except ValueError:
        unknown_id_rejected = True

    run_test(
        "Reject unknown source IDs",
        unknown_id_rejected,
    )

    # Test 7: Reject empty source references.
    empty_ids_rejected = False

    try:
        _validate_source_ids(
            [],
            set(SOURCE_MAP),
        )
    except ValueError:
        empty_ids_rejected = True

    run_test(
        "Reject empty source references",
        empty_ids_rejected,
    )

    print("\nAll contradiction validation tests passed.")


if __name__ == "__main__":
    main()
