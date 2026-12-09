
import json
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.prompts.gap_recommendation import GAP_RECOMMENDATION_PROMPT
from app.schemas.gap_recommendation import (
    GapRecommendationAnalysis,
    ResearchGapRecommendation,
)


IMPACT_VALUES = {
    "low": 25,
    "moderate": 60,
    "high": 90,
}

FEASIBILITY_VALUES = {
    "low": 25,
    "moderate": 60,
    "high": 90,
}

PRIORITY_THRESHOLDS = (
    (80, "critical"),
    (65, "high"),
    (45, "moderate"),
    (0, "low"),
)


def _normalize_text(value: str) -> str:
    """Normalize text for reliable reference matching."""

    return re.sub(r"\s+", " ", value.strip()).casefold()


def _build_gap_catalog(
    research_gap_analysis: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Build a canonical catalog from Feature 16 gap analysis."""

    catalog: dict[str, dict[str, Any]] = {}

    gap_groups = (
        "evidence_gaps",
        "understudied_areas",
        "methodological_gaps",
    )

    for group_name in gap_groups:
        items = research_gap_analysis.get(group_name, [])

        if not isinstance(items, list):
            continue

        for item in items:
            if not isinstance(item, dict):
                continue

            title = item.get("title")

            if not isinstance(title, str) or not title.strip():
                continue

            normalized_title = _normalize_text(title)

            if normalized_title:
                catalog[normalized_title] = {
                    "gap_title": title.strip(),
                    "description": item.get("description", ""),
                    "reason": item.get("reason", ""),
                    "certainty": item.get("certainty", "possible"),
                    "related_source_ids": item.get(
                        "related_source_ids", []
                    ),
                    "evidence": item.get("evidence", []),
                }

    unanswered_questions = research_gap_analysis.get(
        "unanswered_questions",
        [],
    )

    if isinstance(unanswered_questions, list):
        for item in unanswered_questions:
            if not isinstance(item, dict):
                continue

            question = item.get("question")

            if not isinstance(question, str) or not question.strip():
                continue

            normalized_question = _normalize_text(question)

            if normalized_question:
                catalog[normalized_question] = {
                    "gap_title": question.strip(),
                    "description": item.get("reason", ""),
                    "reason": item.get("reason", ""),
                    "certainty": item.get("certainty", "possible"),
                    "related_source_ids": item.get(
                        "related_source_ids", []
                    ),
                    "evidence": item.get("evidence", []),
                }

    return catalog


def _calculate_priority_score(
    recommendation: ResearchGapRecommendation,
    gap: dict[str, Any],
    hypotheses: list[dict[str, Any]],
) -> int:
    """Calculate a deterministic priority score."""

    impact_score = IMPACT_VALUES.get(
        recommendation.impact,
        IMPACT_VALUES["moderate"],
    )

    feasibility_score = FEASIBILITY_VALUES.get(
        recommendation.feasibility,
        FEASIBILITY_VALUES["moderate"],
    )

    certainty = str(gap.get("certainty", "possible")).lower()

    certainty_score = {
        "high": 90,
        "moderate": 65,
        "low": 35,
        "possible": 45,
    }.get(certainty, 45)

    valid_hypothesis_links = [
        index
        for index in recommendation.linked_hypothesis_indices
        if 0 <= index < len(hypotheses)
    ]

    hypothesis_score = 85 if valid_hypothesis_links else 45

    score = (
        impact_score * 0.35
        + feasibility_score * 0.30
        + certainty_score * 0.20
        + hypothesis_score * 0.15
    )

    return max(0, min(100, round(score)))


def _resolve_priority(score: int) -> str:
    """Map a calculated score to a priority level."""

    for threshold, priority in PRIORITY_THRESHOLDS:
        if score >= threshold:
            return priority

    return "low"


def _validate_recommendations(
    analysis: GapRecommendationAnalysis,
    gap_catalog: dict[str, dict[str, Any]],
    hypotheses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate gap references and hypothesis indices."""

    validated: list[dict[str, Any]] = []
    seen_gaps: set[str] = set()

    for recommendation in analysis.recommendations:
        normalized_title = _normalize_text(recommendation.gap_title)

        gap = gap_catalog.get(normalized_title)

        if gap is None or normalized_title in seen_gaps:
            continue

        seen_gaps.add(normalized_title)

        valid_indices = []

        for index in recommendation.linked_hypothesis_indices:
            if (
                isinstance(index, int)
                and not isinstance(index, bool)
                and 0 <= index < len(hypotheses)
                and index not in valid_indices
            ):
                valid_indices.append(index)

        validated_recommendation = recommendation.model_copy(
            update={
                "gap_title": gap["gap_title"],
                "linked_hypothesis_indices": valid_indices,
            }
        )

        score = _calculate_priority_score(
            validated_recommendation,
            gap,
            hypotheses,
        )

        validated_recommendation = validated_recommendation.model_copy(
            update={
                "priority_score": score,
                "priority": _resolve_priority(score),
            }
        )

        validated.append(
            validated_recommendation.model_dump()
        )

    validated.sort(
        key=lambda item: item["priority_score"],
        reverse=True,
    )

    return validated[:10]


def generate_gap_recommendations(
    research_topic: str,
    research_gap_analysis: dict[str, Any],
    hypotheses: list[dict[str, Any]],
    source_context: str = "",
) -> dict[str, Any]:
    """Generate actionable research gap recommendations."""

    gap_catalog = _build_gap_catalog(research_gap_analysis)

    if not gap_catalog:
        return {
            "research_gap_recommendations": [],
            "research_gap_recommendation_count": 0,
            "overall_gap_recommendation_assessment": (
                "No validated research gaps are available "
                "for recommendation generation."
            ),
            "gap_recommendation_limitations": [
                "Research gap analysis did not provide any usable gaps."
            ],
        }

    if not isinstance(hypotheses, list):
        hypotheses = []

    safe_hypotheses = [
        item for item in hypotheses if isinstance(item, dict)
    ]

    compact_gaps = list(gap_catalog.values())[:20]
    compact_hypotheses = safe_hypotheses[:12]

    prompt = GAP_RECOMMENDATION_PROMPT.format(
        research_topic=research_topic[:1000],
        research_gaps=json.dumps(
            compact_gaps,
            ensure_ascii=False,
            default=str,
        )[:12000],
        hypotheses=json.dumps(
            compact_hypotheses,
            ensure_ascii=False,
            default=str,
        )[:10000],
        source_context=source_context[:10000],
    )

    try:
        llm = ChatGroq(
            model=settings.GROQ_MODEL,
            temperature=0.1,
            api_key=settings.GROQ_API_KEY,
        )

        structured_llm = llm.with_structured_output(
            GapRecommendationAnalysis,
            method="json_mode",
        )

        analysis = structured_llm.invoke(prompt)

        if isinstance(analysis, dict):
            analysis = GapRecommendationAnalysis.model_validate(
                analysis
            )

        recommendations = _validate_recommendations(
            analysis,
            gap_catalog,
            safe_hypotheses,
        )

        return {
            "research_gap_recommendations": recommendations,
            "research_gap_recommendation_count": len(recommendations),
            "overall_gap_recommendation_assessment": (
                analysis.overall_assessment
            ),
            "gap_recommendation_limitations": (
                analysis.generation_limitations
            ),
        }

    except Exception:
        return {
            "research_gap_recommendations": [],
            "research_gap_recommendation_count": 0,
            "overall_gap_recommendation_assessment": (
                "Research gap recommendations could not be "
                "generated reliably."
            ),
            "gap_recommendation_limitations": [
                "The recommendation generation process failed "
                "or returned invalid structured output."
            ],
        }
