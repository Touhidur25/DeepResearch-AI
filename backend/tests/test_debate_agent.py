
import pytest

from app.agents.debate_agent import (
    _build_research_context,
    _validate_evidence_items,
    _validate_judge_result,
    _validate_rebuttals,
    _validate_side_result,
)
from app.schemas.debate import (
    DebateJudgeResult,
    DebateRebuttalResult,
    DebateSideResult,
)


@pytest.fixture
def research_result():
    return {
        "topic": "Artificial Intelligence",
        "source_summaries": [
            {
                "source_id": "source-1",
                "title": "AI Research",
                "url": "https://example.com/ai",
                "summary": "AI can support research workflows.",
                "credibility_score": 0.9,
                "source_category": "academic",
                "evidence_quotes": [
                    "AI systems can support research workflows."
                ],
                "extracted_content": (
                    "Artificial intelligence can support "
                    "research workflows in several ways."
                ),
            },
            {
                "source_id": "source-2",
                "title": "AI Limitations",
                "url": "https://example.com/limitations",
                "summary": "AI systems have limitations.",
                "credibility_score": 0.8,
                "source_category": "research",
                "evidence_quotes": [
                    "AI systems can produce inaccurate results."
                ],
                "extracted_content": (
                    "AI systems can produce inaccurate results "
                    "without sufficient validation."
                ),
            },
        ],
        "verified_findings": [
            {
                "finding": "AI can support research workflows.",
                "explanation": "Research assistance.",
                "confidence": "high",
                "verification_status": "verified",
                "evidence": [
                    {
                        "source_id": "source-1",
                        "quote": (
                            "Artificial intelligence can support "
                            "research workflows"
                        ),
                    }
                ],
            }
        ],
        "contradictions": [
            {
                "topic": "AI reliability",
                "classification": "contextual_difference",
                "classification_reason": "Different evaluation contexts.",
                "position_a": "AI can support research.",
                "position_b": "AI can produce inaccurate results.",
                "position_a_evidence": [
                    {
                        "source_id": "source-1",
                        "quote": (
                            "Artificial intelligence can support "
                            "research workflows"
                        ),
                    }
                ],
                "position_b_evidence": [
                    {
                        "source_id": "source-2",
                        "quote": (
                            "AI systems can produce inaccurate results"
                        ),
                    }
                ],
            }
        ],
    }


@pytest.fixture
def summary_map(research_result):
    _, mapping = _build_research_context(research_result)
    return mapping


def make_side_result(position="pro", evidence=None):
    if evidence is None:
        evidence = [
            {
                "source_id": "source-1",
                "quote": (
                    "Artificial intelligence can support "
                    "research workflows"
                ),
            }
        ]

    return DebateSideResult.model_validate(
        {
            "position": position,
            "overall_case": "AI has a meaningful research role.",
            "arguments": [
                {
                    "title": "Research assistance",
                    "claim": "AI can support research workflows.",
                    "reasoning": (
                        "The source describes research workflow support."
                    ),
                    "evidence": evidence,
                }
            ],
            "strongest_argument": "Research workflow support.",
            "potential_weaknesses": [
                "AI outputs still require validation."
            ],
        }
    )


def test_build_research_context_returns_compact_context_and_source_map(
    research_result,
):
    context, summary_map = _build_research_context(research_result)

    assert context["topic"] == "Artificial Intelligence"
    assert len(context["sources"]) == 2
    assert len(context["verified_findings"]) == 1
    assert len(context["contradictions"]) == 1

    assert "source-1" in summary_map
    assert "source-2" in summary_map

    # Original extracted content must remain available
    # for exact evidence validation.
    assert summary_map["source-1"]["extracted_content"] == (
        research_result["source_summaries"][0]["extracted_content"]
    )


def test_build_research_context_keeps_source_map_beyond_context_limit():
    sources = [
        {
            "source_id": f"source-{index}",
            "summary": f"Summary {index}",
            "extracted_content": f"Original content {index}",
        }
        for index in range(15)
    ]

    context, summary_map = _build_research_context(
        {
            "topic": "Test topic",
            "source_summaries": sources,
        }
    )

    assert len(context["sources"]) == 12
    assert len(summary_map) == 15
    assert "source-14" in summary_map


def test_validate_evidence_accepts_exact_quote(summary_map):
    evidence = [
        {
            "source_id": "source-1",
            "quote": (
                "Artificial intelligence can support "
                "research workflows"
            ),
        }
    ]

    result = _validate_evidence_items(
        evidence,
        summary_map,
    )

    assert len(result) == 1
    assert result[0]["source_id"] == "source-1"


def test_validate_evidence_is_case_insensitive(summary_map):
    evidence = [
        {
            "source_id": "source-1",
            "quote": (
                "ARTIFICIAL INTELLIGENCE CAN SUPPORT "
                "RESEARCH WORKFLOWS"
            ),
        }
    ]

    result = _validate_evidence_items(
        evidence,
        summary_map,
    )

    assert len(result) == 1


def test_validate_evidence_rejects_unknown_source_id(summary_map):
    evidence = [
        {
            "source_id": "unknown-source",
            "quote": (
                "Artificial intelligence can support "
                "research workflows"
            ),
        }
    ]

    result = _validate_evidence_items(
        evidence,
        summary_map,
    )

    assert result == []


def test_validate_evidence_rejects_fabricated_quote(summary_map):
    evidence = [
        {
            "source_id": "source-1",
            "quote": "AI guarantees perfect research results.",
        }
    ]

    result = _validate_evidence_items(
        evidence,
        summary_map,
    )

    assert result == []


def test_validate_evidence_rejects_short_quote(summary_map):
    evidence = [
        {
            "source_id": "source-1",
            "quote": "AI helps",
        }
    ]

    result = _validate_evidence_items(
        evidence,
        summary_map,
    )

    assert result == []


def test_validate_evidence_removes_duplicates(summary_map):
    quote = (
        "Artificial intelligence can support "
        "research workflows"
    )

    evidence = [
        {
            "source_id": "source-1",
            "quote": quote,
        },
        {
            "source_id": "source-1",
            "quote": quote.upper(),
        },
    ]

    result = _validate_evidence_items(
        evidence,
        summary_map,
    )

    assert len(result) == 1


def test_validate_side_result_accepts_valid_pro_arguments(summary_map):
    result = make_side_result(position="pro")

    validated = _validate_side_result(
        result,
        "pro",
        summary_map,
    )

    assert validated["position"] == "pro"
    assert len(validated["arguments"]) == 1
    assert len(validated["arguments"][0]["evidence"]) == 1


def test_validate_side_result_rejects_wrong_position(summary_map):
    result = make_side_result(position="con")

    with pytest.raises(
        ValueError,
        match="Expected pro position",
    ):
        _validate_side_result(
            result,
            "pro",
            summary_map,
        )


def test_validate_side_result_rejects_arguments_without_valid_evidence(
    summary_map,
):
    result = make_side_result(
        position="pro",
        evidence=[
            {
                "source_id": "unknown-source",
                "quote": "This quotation does not exist in any source.",
            }
        ],
    )

    with pytest.raises(
        ValueError,
        match="any arguments with valid evidence",
    ):
        _validate_side_result(
            result,
            "pro",
            summary_map,
        )


def test_validate_rebuttals_keeps_only_valid_evidence(summary_map):
    result = DebateRebuttalResult.model_validate(
        {
            "pro_rebuttals": [
                {
                    "target_argument": "AI is unreliable.",
                    "response": "The evidence describes research support.",
                    "evidence": [
                        {
                            "source_id": "source-1",
                            "quote": (
                                "Artificial intelligence can support "
                                "research workflows"
                            ),
                        }
                    ],
                },
                {
                    "target_argument": "AI guarantees accuracy.",
                    "response": "Unsupported rebuttal.",
                    "evidence": [
                        {
                            "source_id": "unknown-source",
                            "quote": (
                                "This quotation does not exist "
                                "in any source."
                            ),
                        }
                    ],
                },
            ],
            "con_rebuttals": [],
        }
    )

    validated = _validate_rebuttals(
        result,
        summary_map,
    )

    assert len(validated["pro_rebuttals"]) == 1
    assert validated["con_rebuttals"] == []


def test_validate_judge_accepts_pro_winner():
    result = DebateJudgeResult.model_validate(
        {
            "winner": "pro",
            "pro_score": 8,
            "con_score": 6,
            "evaluation": "The pro side presented stronger evidence.",
            "strongest_pro_argument": "Strong pro argument.",
            "strongest_con_argument": "Strong con argument.",
            "key_deciding_factors": ["Evidence quality"],
            "limitations": [],
            "final_conclusion": "The pro side wins.",
        }
    )

    validated = _validate_judge_result(result)

    assert validated["winner"] == "pro"
    assert validated["pro_score"] == 8


def test_validate_judge_accepts_tie():
    result = DebateJudgeResult.model_validate(
        {
            "winner": "tie",
            "pro_score": 7,
            "con_score": 7,
            "evaluation": "Both sides presented comparable arguments.",
            "strongest_pro_argument": "Strong pro argument.",
            "strongest_con_argument": "Strong con argument.",
            "key_deciding_factors": [],
            "limitations": [],
            "final_conclusion": "Neither side has a decisive advantage.",
        }
    )

    validated = _validate_judge_result(result)

    assert validated["winner"] == "tie"


def test_validate_judge_rejects_winner_score_mismatch():
    result = DebateJudgeResult.model_validate(
        {
            "winner": "pro",
            "pro_score": 5,
            "con_score": 8,
            "evaluation": "The con side presented stronger evidence.",
            "strongest_pro_argument": "Strong pro argument.",
            "strongest_con_argument": "Strong con argument.",
            "key_deciding_factors": [],
            "limitations": [],
            "final_conclusion": "The con side wins.",
        }
    )

    with pytest.raises(
        ValueError,
        match="does not match",
    ):
        _validate_judge_result(result)


@pytest.mark.parametrize(
    ("pro_score", "con_score"),
    [
        (-1, 5),
        (11, 5),
        (5, -1),
        (5, 11),
    ],
)
def test_judge_schema_rejects_scores_outside_range(
    pro_score,
    con_score,
):
    with pytest.raises(ValueError):
        DebateJudgeResult.model_validate(
            {
                "winner": "pro",
                "pro_score": pro_score,
                "con_score": con_score,
                "evaluation": "Evaluation.",
                "strongest_pro_argument": "Pro argument.",
                "strongest_con_argument": "Con argument.",
                "key_deciding_factors": [],
                "limitations": [],
                "final_conclusion": "Conclusion.",
            }
        )
