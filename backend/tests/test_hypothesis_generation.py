
import pytest

from app.agents import hypothesis_generator
from app.agents.hypothesis_generator import (
    _deduplicate_hypotheses,
    _is_exact_evidence,
    _prepare_source_summaries,
    _validate_evidence_items,
    _validate_hypothesis,
    generate_research_hypotheses,
)
from app.graphs import nodes
from app.schemas.hypothesis import (
    HypothesisAnalysis,
    HypothesisEvidence,
    ResearchHypothesis,
)


SOURCE_ID = "source-001"

ORIGINAL_CONTENT = (
    "Longitudinal studies show that regular physical activity "
    "is associated with improved cardiovascular health."
)

SUPPORTING_QUOTE = (
    "regular physical activity is associated with improved "
    "cardiovascular health"
)

CONTRADICTING_QUOTE = (
    "Longitudinal studies show that regular physical activity"
)


def make_hypothesis(
    *,
    supporting_evidence=None,
    contradicting_evidence=None,
    confidence="high",
    evidence_status="supported",
    hypothesis="Regular physical activity improves cardiovascular health.",
):
    return ResearchHypothesis(
        hypothesis=hypothesis,
        hypothesis_type="associative",
        rationale=(
            "The available research suggests a relationship "
            "between physical activity and cardiovascular health."
        ),
        supporting_evidence=supporting_evidence or [],
        contradicting_evidence=contradicting_evidence or [],
        evidence_status=evidence_status,
        testability="moderate",
        testability_explanation=(
            "The relationship can be investigated using "
            "longitudinal health data."
        ),
        suggested_method=(
            "Conduct a longitudinal observational study."
        ),
        required_data=[
            "Physical activity measurements",
            "Cardiovascular health measurements",
        ],
        confidence=confidence,
        limitations=[],
    )


def make_evidence(
    source_id=SOURCE_ID,
    quote=SUPPORTING_QUOTE,
):
    return HypothesisEvidence(
        source_id=source_id,
        quote=quote,
    )


@pytest.fixture
def valid_source_data():
    return [
        {
            "source_id": SOURCE_ID,
            "title": "Physical Activity Research",
            "summary": "Research about physical activity.",
            "key_points": [
                "Physical activity is associated with health."
            ],
            "evidence_quotes": [
                SUPPORTING_QUOTE,
            ],
            "limitations": [],
            "extracted_content": ORIGINAL_CONTENT,
        }
    ]


@pytest.fixture
def original_contents():
    return {
        SOURCE_ID: ORIGINAL_CONTENT,
    }


@pytest.fixture
def valid_source_ids():
    return {
        SOURCE_ID,
    }


def test_exact_evidence_is_accepted():
    assert _is_exact_evidence(
        SUPPORTING_QUOTE,
        ORIGINAL_CONTENT,
    )


def test_evidence_validation_ignores_case_and_whitespace():
    quote = (
        "REGULAR   PHYSICAL ACTIVITY is ASSOCIATED "
        "with improved cardiovascular health"
    )

    assert _is_exact_evidence(
        quote,
        ORIGINAL_CONTENT,
    )


def test_fabricated_evidence_is_rejected():
    assert not _is_exact_evidence(
        "Physical activity guarantees perfect health outcomes.",
        ORIGINAL_CONTENT,
    )


def test_short_evidence_is_rejected():
    assert not _is_exact_evidence(
        "Health",
        ORIGINAL_CONTENT,
    )


def test_source_preparation_preserves_original_content(
    valid_source_data,
):
    prepared, original_contents = _prepare_source_summaries(
        valid_source_data
    )

    assert len(prepared) == 1

    assert original_contents[SOURCE_ID] == ORIGINAL_CONTENT

    assert "extracted_content" not in prepared[0]


def test_source_preparation_limits_sources(
    valid_source_data,
):
    sources = [
        {
            **valid_source_data[0],
            "source_id": f"source-{index}",
        }
        for index in range(25)
    ]

    prepared, original_contents = _prepare_source_summaries(
        sources
    )

    assert len(prepared) == 20
    assert len(original_contents) == 20


def test_evidence_validation_accepts_exact_quote(
    valid_source_ids,
    original_contents,
):
    evidence = [
        make_evidence(),
    ]

    result = _validate_evidence_items(
        evidence,
        valid_source_ids,
        original_contents,
    )

    assert len(result) == 1
    assert result[0]["source_id"] == SOURCE_ID
    assert result[0]["quote"] == SUPPORTING_QUOTE


def test_evidence_validation_rejects_unknown_source(
    original_contents,
):
    evidence = [
        make_evidence(source_id="unknown-source"),
    ]

    result = _validate_evidence_items(
        evidence,
        {SOURCE_ID},
        original_contents,
    )

    assert result == []


def test_evidence_validation_rejects_fabricated_quote(
    valid_source_ids,
    original_contents,
):
    evidence = [
        make_evidence(
            quote="Physical activity guarantees perfect health outcomes."
        ),
    ]

    result = _validate_evidence_items(
        evidence,
        valid_source_ids,
        original_contents,
    )

    assert result == []


def test_duplicate_evidence_is_removed(
    valid_source_ids,
    original_contents,
):
    evidence = [
        make_evidence(),
        make_evidence(
            quote=SUPPORTING_QUOTE.upper(),
        ),
    ]

    result = _validate_evidence_items(
        evidence,
        valid_source_ids,
        original_contents,
    )

    assert len(result) == 1


def test_supported_hypothesis_confidence_is_recalibrated(
    valid_source_ids,
    original_contents,
):
    hypothesis = make_hypothesis(
        supporting_evidence=[
            make_evidence(),
        ],
        confidence="high",
    )

    result = _validate_hypothesis(
        hypothesis,
        valid_source_ids,
        original_contents,
    )

    assert result["evidence_status"] == "supported"
    assert result["confidence"] == "moderate"
    assert len(result["supporting_evidence"]) == 1


def test_contested_hypothesis_confidence_is_reduced(
    valid_source_ids,
    original_contents,
):
    hypothesis = make_hypothesis(
        supporting_evidence=[],
        contradicting_evidence=[
            make_evidence(),
        ],
        confidence="high",
    )

    result = _validate_hypothesis(
        hypothesis,
        valid_source_ids,
        original_contents,
    )

    assert result["evidence_status"] == "contested"
    assert result["confidence"] == "low"


def test_mixed_hypothesis_confidence_is_reduced(
    valid_source_ids,
    original_contents,
):
    hypothesis = make_hypothesis(
        supporting_evidence=[
            make_evidence(),
        ],
        contradicting_evidence=[
            make_evidence(
                quote=CONTRADICTING_QUOTE,
            ),
        ],
        confidence="high",
    )

    result = _validate_hypothesis(
        hypothesis,
        valid_source_ids,
        original_contents,
    )

    assert result["evidence_status"] == "mixed"
    assert result["confidence"] == "moderate"


def test_exploratory_hypothesis_gets_insufficient_confidence(
    valid_source_ids,
    original_contents,
):
    hypothesis = make_hypothesis(
        supporting_evidence=[],
        contradicting_evidence=[],
        confidence="high",
    )

    result = _validate_hypothesis(
        hypothesis,
        valid_source_ids,
        original_contents,
    )

    assert result["evidence_status"] == "exploratory"
    assert result["confidence"] == "insufficient"
    assert result["limitations"]


def test_invalid_evidence_changes_supported_to_exploratory(
    valid_source_ids,
    original_contents,
):
    hypothesis = make_hypothesis(
        supporting_evidence=[
            make_evidence(
                quote="This fabricated quotation is not in the source."
            ),
        ],
        confidence="high",
    )

    result = _validate_hypothesis(
        hypothesis,
        valid_source_ids,
        original_contents,
    )

    assert result["evidence_status"] == "exploratory"
    assert result["confidence"] == "insufficient"
    assert result["supporting_evidence"] == []


def test_duplicate_hypotheses_are_removed():
    first = {
        "hypothesis": "Regular physical activity improves health.",
    }

    second = {
        "hypothesis": "  REGULAR physical activity improves health. ",
    }

    third = {
        "hypothesis": "Longitudinal research improves health outcomes.",
    }

    result = _deduplicate_hypotheses(
        [first, second, third]
    )

    assert len(result) == 2


def test_missing_topic_raises_value_error(
    monkeypatch,
):
    monkeypatch.setattr(
        hypothesis_generator,
        "_get_llm",
        lambda: pytest.fail("LLM should not be initialized."),
    )

    with pytest.raises(ValueError):
        generate_research_hypotheses(
            {
                "topic": "",
                "source_summaries": [],
            }
        )


def test_empty_sources_skip_llm(
    monkeypatch,
):
    monkeypatch.setattr(
        hypothesis_generator,
        "_get_llm",
        lambda: pytest.fail("LLM should not be initialized."),
    )

    result = generate_research_hypotheses(
        {
            "topic": "Physical activity and health",
            "source_summaries": [],
        }
    )

    assert result["hypotheses"] == []
    assert result["hypothesis_count"] == 0
    assert result["current_stage"] == "hypothesis_generation_completed"


def test_successful_generation_uses_mocked_llm(
    monkeypatch,
    valid_source_data,
):
    expected_hypothesis = make_hypothesis(
        supporting_evidence=[
            make_evidence(),
        ],
        confidence="high",
    )

    analysis = HypothesisAnalysis(
        hypotheses=[
            expected_hypothesis,
        ],
        overall_assessment=(
            "The available evidence supports further investigation."
        ),
        generation_limitations=[
            "Additional longitudinal data may be needed."
        ],
    )

    class FakeStructuredLLM:

        def invoke(self, prompt):
            assert "Physical activity and health" in prompt
            assert SOURCE_ID in prompt

            return analysis

    class FakeLLM:

        def with_structured_output(
            self,
            schema,
            method,
        ):
            assert schema is HypothesisAnalysis
            assert method == "json_mode"

            return FakeStructuredLLM()

    monkeypatch.setattr(
        hypothesis_generator,
        "_get_llm",
        lambda: FakeLLM(),
    )

    result = generate_research_hypotheses(
        {
            "topic": "Physical activity and health",
            "output_language": "english",
            "source_summaries": valid_source_data,
            "findings": [],
            "contradictions": [],
            "research_questions": [],
            "overall_confidence": "moderate",
        }
    )

    assert result["hypothesis_count"] == 1
    assert result["hypotheses"][0]["evidence_status"] == "supported"
    assert result["hypotheses"][0]["confidence"] == "moderate"
    assert result["current_stage"] == "hypothesis_generation_completed"


def test_hypothesis_node_maps_agent_result(
    monkeypatch,
):
    expected_result = {
        "hypotheses": [
            {
                "hypothesis": "A test hypothesis.",
            }
        ],
        "hypothesis_count": 1,
        "overall_hypothesis_assessment": "Further research is needed.",
        "hypothesis_generation_limitations": [],
        "current_stage": "hypothesis_generation_completed",
    }

    monkeypatch.setattr(
        nodes,
        "generate_research_hypotheses",
        lambda state: expected_result,
    )

    result = nodes.generate_research_hypotheses_node(
        {
            "topic": "Testing",
        }
    )

    assert result["hypotheses"] == expected_result["hypotheses"]
    assert result["hypothesis_count"] == 1
    assert result["progress"] == 100
    assert result["current_stage"] == "hypothesis_generation_completed"
