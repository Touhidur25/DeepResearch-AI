
from typing import Any

import pytest

from app.agents import gap_recommendation_agent as agent
from app.graphs import nodes
from app.schemas.gap_recommendation import (
    GapRecommendationAnalysis,
    ResearchGapRecommendation,
)


@pytest.fixture
def gap_analysis() -> dict[str, Any]:
    return {
        "evidence_gaps": [
            {
                "title": "Limited longitudinal data",
                "description": "Long-term evidence is limited.",
                "reason": "Most studies use short observation periods.",
                "certainty": "high",
                "related_source_ids": ["source-1"],
                "evidence": [],
            }
        ],
        "understudied_areas": [
            {
                "title": "Understudied rural populations",
                "description": "Rural populations receive limited attention.",
                "reason": "Few studies include rural participants.",
                "certainty": "moderate",
                "related_source_ids": ["source-2"],
                "evidence": [],
            }
        ],
        "methodological_gaps": [
            {
                "title": "Lack of mixed-method approaches",
                "description": "Mixed-method research is limited.",
                "reason": "Most studies use quantitative methods.",
                "certainty": "low",
                "related_source_ids": ["source-3"],
                "evidence": [],
            }
        ],
        "unanswered_questions": [
            {
                "question": "How do outcomes change over time?",
                "reason": "Existing studies do not answer this question.",
                "certainty": "possible",
                "related_source_ids": ["source-1"],
                "evidence": [],
            }
        ],
    }


@pytest.fixture
def hypotheses() -> list[dict[str, Any]]:
    return [
        {
            "hypothesis": "Longer observation periods improve outcome estimates.",
            "hypothesis_type": "predictive",
            "confidence": "moderate",
        },
        {
            "hypothesis": "Rural and urban outcomes differ.",
            "hypothesis_type": "comparative",
            "confidence": "moderate",
        },
    ]


def make_recommendation(
    gap_title: str,
    **overrides: Any,
) -> ResearchGapRecommendation:
    values = {
        "gap_title": gap_title,
        "opportunity": (
            "Conduct a focused investigation to address "
            "the identified research limitation."
        ),
        "research_questions": [
            "How can this research gap be addressed?"
        ],
        "linked_hypothesis_indices": [0],
        "suggested_methodology": (
            "Use a longitudinal research design with "
            "appropriate statistical analysis."
        ),
        "required_data": ["Longitudinal participant data"],
        "expected_contribution": (
            "The study may improve the available evidence "
            "and support future research."
        ),
        "impact": "high",
        "feasibility": "high",
        "priority": "low",
        "priority_score": 1,
        "limitations": [],
    }

    values.update(overrides)

    return ResearchGapRecommendation(**values)


class FakeStructuredLLM:
    def __init__(self, response: Any):
        self.response = response
        self.received_prompt = None

    def invoke(self, prompt: str) -> Any:
        self.received_prompt = prompt
        return self.response


class FakeChatGroq:
    def __init__(
        self,
        response: Any,
        **kwargs: Any,
    ):
        self.response = response
        self.kwargs = kwargs
        self.structured_llm = FakeStructuredLLM(response)

    def with_structured_output(
        self,
        schema: Any,
        method: str,
    ) -> FakeStructuredLLM:
        assert schema is GapRecommendationAnalysis
        assert method == "json_mode"

        return self.structured_llm


def test_build_gap_catalog_includes_all_gap_categories(
    gap_analysis: dict[str, Any],
) -> None:
    catalog = agent._build_gap_catalog(gap_analysis)

    assert len(catalog) == 4

    assert "limited longitudinal data" in catalog
    assert "understudied rural populations" in catalog
    assert "lack of mixed-method approaches" in catalog
    assert "how do outcomes change over time?" in catalog


def test_generate_recommendations_skips_llm_without_gaps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_llm_call(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("LLM must not be called without gaps.")

    monkeypatch.setattr(
        agent,
        "ChatGroq",
        unexpected_llm_call,
    )

    result = agent.generate_gap_recommendations(
        research_topic="Research topic",
        research_gap_analysis={},
        hypotheses=[],
    )

    assert result["research_gap_recommendations"] == []
    assert result["research_gap_recommendation_count"] == 0
    assert result["gap_recommendation_limitations"]


def test_priority_score_is_deterministic(
    gap_analysis: dict[str, Any],
    hypotheses: list[dict[str, Any]],
) -> None:
    catalog = agent._build_gap_catalog(gap_analysis)

    recommendation = make_recommendation(
        "Limited longitudinal data",
    )

    score = agent._calculate_priority_score(
        recommendation,
        catalog["limited longitudinal data"],
        hypotheses,
    )

    assert score == 89
    assert agent._resolve_priority(score) == "critical"


def test_validate_recommendations_rejects_unknown_and_duplicate_gaps(
    gap_analysis: dict[str, Any],
    hypotheses: list[dict[str, Any]],
) -> None:
    catalog = agent._build_gap_catalog(gap_analysis)

    analysis = GapRecommendationAnalysis(
        recommendations=[
            make_recommendation(
                " limited longitudinal DATA ",
                linked_hypothesis_indices=[0, 99, 0, -1],
            ),
            make_recommendation(
                "Limited longitudinal data",
            ),
            make_recommendation(
                "Unknown research gap",
            ),
        ]
    )

    result = agent._validate_recommendations(
        analysis,
        catalog,
        hypotheses,
    )

    assert len(result) == 1

    recommendation = result[0]

    assert recommendation["gap_title"] == "Limited longitudinal data"
    assert recommendation["linked_hypothesis_indices"] == [0]
    assert recommendation["priority_score"] == 89
    assert recommendation["priority"] == "critical"


def test_generate_recommendations_recalculates_llm_priority(
    monkeypatch: pytest.MonkeyPatch,
    gap_analysis: dict[str, Any],
    hypotheses: list[dict[str, Any]],
) -> None:
    recommendation = make_recommendation(
        "Limited longitudinal data",
        priority="low",
        priority_score=1,
    )

    analysis = GapRecommendationAnalysis(
        recommendations=[recommendation],
        overall_assessment="A useful research opportunity was identified.",
        generation_limitations=["Limited source coverage."],
    )

    fake_llm = FakeChatGroq(analysis)

    monkeypatch.setattr(
        agent,
        "ChatGroq",
        lambda **kwargs: fake_llm,
    )

    result = agent.generate_gap_recommendations(
        research_topic="Research on longitudinal outcomes",
        research_gap_analysis=gap_analysis,
        hypotheses=hypotheses,
        source_context="Relevant verified research findings.",
    )

    assert result["research_gap_recommendation_count"] == 1

    generated = result["research_gap_recommendations"][0]

    assert generated["priority_score"] == 89
    assert generated["priority"] == "critical"

    assert result["overall_gap_recommendation_assessment"] == (
        "A useful research opportunity was identified."
    )

    assert result["gap_recommendation_limitations"] == [
        "Limited source coverage."
    ]

    assert fake_llm.structured_llm.received_prompt is not None
    assert "Research on longitudinal outcomes" in (
        fake_llm.structured_llm.received_prompt
    )


def test_generate_recommendations_handles_llm_failure(
    monkeypatch: pytest.MonkeyPatch,
    gap_analysis: dict[str, Any],
) -> None:
    class FailingLLM:
        def with_structured_output(
            self,
            schema: Any,
            method: str,
        ) -> Any:
            raise RuntimeError("Simulated LLM failure.")

    monkeypatch.setattr(
        agent,
        "ChatGroq",
        lambda **kwargs: FailingLLM(),
    )

    result = agent.generate_gap_recommendations(
        research_topic="Research topic",
        research_gap_analysis=gap_analysis,
        hypotheses=[],
    )

    assert result["research_gap_recommendations"] == []
    assert result["research_gap_recommendation_count"] == 0
    assert "could not be generated reliably" in (
        result["overall_gap_recommendation_assessment"]
    )


def test_gap_recommendation_graph_node(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_result = {
        "research_gap_recommendations": [
            {"gap_title": "Limited longitudinal data"}
        ],
        "research_gap_recommendation_count": 1,
        "overall_gap_recommendation_assessment": "Recommendations generated.",
        "gap_recommendation_limitations": [],
    }

    captured: dict[str, Any] = {}

    def fake_generate_recommendations(
        **kwargs: Any,
    ) -> dict[str, Any]:
        captured.update(kwargs)
        return expected_result

    monkeypatch.setattr(
        nodes,
        "generate_gap_recommendations",
        fake_generate_recommendations,
    )

    state = {
        "topic": "Research topic",
        "unanswered_questions": [{"question": "An unanswered question"}],
        "evidence_gaps": [{"title": "Limited longitudinal data"}],
        "understudied_areas": [],
        "methodological_gaps": [],
        "hypotheses": [{"hypothesis": "A research hypothesis"}],
        "source_summaries": [{"summary": "A source summary"}],
        "verified_findings": [{"finding": "A verified finding"}],
    }

    result = nodes.generate_research_gap_recommendations_node(state)

    assert captured["research_topic"] == "Research topic"
    assert len(captured["research_gap_analysis"]["unanswered_questions"]) == 1
    assert len(captured["hypotheses"]) == 1
    assert "source_summaries" in captured["source_context"]
    assert "verified_findings" in captured["source_context"]

    assert result["research_gap_recommendations"] == (
        expected_result["research_gap_recommendations"]
    )
    assert result["research_gap_recommendation_count"] == 1
    assert result["progress"] == 100
    assert result["current_stage"] == "gap_recommendations_completed"
