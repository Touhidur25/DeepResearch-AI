
import json
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.prompts.research_gap import RESEARCH_GAP_DETECTION_PROMPT
from app.schemas.research_gap import (
    FutureResearchRecommendation,
    ResearchGapAnalysis,
    ResearchGapItem,
    UnansweredResearchQuestion,
)


MAX_SOURCE_SUMMARIES = 20
MAX_FINDINGS = 15
MAX_CONTRADICTIONS = 10
MAX_SOURCE_TEXT = 1200
MAX_EVIDENCE_QUOTES = 3
MAX_EVIDENCE_QUOTE_LENGTH = 220


def _get_llm() -> ChatGroq:
    """Initialize the Groq language model."""

    return ChatGroq(
        api_key=settings.GROQ_API_KEY.strip(),
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )


def _normalize_text(value: str) -> str:
    """Normalize whitespace and casing for evidence comparison."""

    return re.sub(r"\s+", " ", value).strip().casefold()


def _is_exact_evidence(
    quote: str,
    extracted_content: str,
) -> bool:
    """Check whether a quotation exists in the original source content."""

    if not quote or len(quote.strip()) < 10:
        return False

    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(extracted_content)

    return normalized_quote in normalized_content


def _prepare_source_summaries(
    source_summaries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Prepare compact source summaries and retain original content for validation."""

    prepared_sources = []
    original_contents = {}

    for source in source_summaries[:MAX_SOURCE_SUMMARIES]:
        source_id = str(source.get("source_id", "")).strip()

        if not source_id:
            continue

        extracted_content = str(
            source.get("extracted_content", "")
        )

        original_contents[source_id] = extracted_content

        evidence_quotes = source.get("evidence_quotes", [])

        if not isinstance(evidence_quotes, list):
            evidence_quotes = []

        limitations = source.get("limitations", [])

        if not isinstance(limitations, list):
            limitations = []

        prepared_sources.append(
            {
                "source_id": source_id,
                "summary": str(
                    source.get("summary", "")
                )[:MAX_SOURCE_TEXT],
                "key_points": [
                    str(item)[:300]
                    for item in source.get("key_points", [])[:5]
                ],
                "important_claims": [
                    str(item)[:300]
                    for item in source.get("important_claims", [])[:5]
                ],
                "evidence_quotes": [
                    str(item)[:MAX_EVIDENCE_QUOTE_LENGTH]
                    for item in evidence_quotes[:MAX_EVIDENCE_QUOTES]
                ],
                "limitations": [
                    str(item)[:400]
                    for item in limitations[:5]
                ],
            }
        )

    return prepared_sources, original_contents


def _prepare_findings(
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare compact verified finding information."""

    prepared_findings = []

    for finding in findings[:MAX_FINDINGS]:
        prepared_findings.append(
            {
                "finding": str(
                    finding.get("finding", "")
                )[:500],
                "explanation": str(
                    finding.get("explanation", "")
                )[:500],
                "verification_status": finding.get(
                    "verification_status",
                    "unverified",
                ),
                "verification_explanation": str(
                    finding.get("verification_explanation", "")
                )[:400],
                "verified_source_ids": finding.get(
                    "verified_source_ids", []
                )[:10],
                "unsupported_source_ids": finding.get(
                    "unsupported_source_ids", []
                )[:10],
                "verification_confidence": finding.get(
                    "verification_confidence"
                ),
            }
        )

    return prepared_findings


def _prepare_contradictions(
    contradictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare compact contradiction information."""

    prepared_contradictions = []

    for contradiction in contradictions[:MAX_CONTRADICTIONS]:
        prepared_contradictions.append(
            {
                "topic": str(
                    contradiction.get("topic", "")
                )[:300],
                "classification": contradiction.get(
                    "classification",
                    "insufficient_evidence",
                ),
                "classification_reason": str(
                    contradiction.get("classification_reason", "")
                )[:500],
                "explanation": str(
                    contradiction.get("explanation", "")
                )[:400],
                "position_a_source_ids": contradiction.get(
                    "position_a_source_ids", []
                )[:10],
                "position_b_source_ids": contradiction.get(
                    "position_b_source_ids", []
                )[:10],
            }
        )

    return prepared_contradictions


def _validate_related_source_ids(
    source_ids: list[str],
    valid_source_ids: set[str],
) -> bool:
    """Reject entries containing unknown source IDs."""

    return all(
        source_id in valid_source_ids
        for source_id in source_ids
    )


def _validate_gap_evidence(
    evidence_items: list[Any],
    valid_source_ids: set[str],
    original_contents: dict[str, str],
) -> list[dict[str, str]]:
    """Validate evidence quotations against original extracted content."""

    validated_evidence = []

    for evidence in evidence_items:
        source_id = str(
            getattr(evidence, "source_id", "")
        ).strip()

        quote = str(
            getattr(evidence, "quote", "")
        ).strip()

        if source_id not in valid_source_ids:
            continue

        original_content = original_contents.get(source_id, "")

        if not _is_exact_evidence(quote, original_content):
            continue

        validated_evidence.append(
            {
                "source_id": source_id,
                "quote": quote,
            }
        )

    return validated_evidence


def _validate_unanswered_questions(
    questions: list[UnansweredResearchQuestion],
    valid_source_ids: set[str],
    original_contents: dict[str, str],
) -> list[dict[str, Any]]:
    """Validate unanswered research questions."""

    validated_questions = []

    for question in questions:
        source_ids = list(
            dict.fromkeys(question.related_source_ids)
        )

        if not _validate_related_source_ids(
            source_ids,
            valid_source_ids,
        ):
            continue

        evidence = _validate_gap_evidence(
            question.evidence,
            valid_source_ids,
            original_contents,
        )

        certainty = question.certainty

        if certainty == "observed_in_available_sources" and not evidence:
            certainty = "possible_gap"

        validated_questions.append(
            {
                "question": question.question,
                "reason": question.reason,
                "certainty": certainty,
                "related_source_ids": source_ids,
                "evidence": evidence,
            }
        )

    return validated_questions


def _validate_gap_items(
    items: list[ResearchGapItem],
    valid_source_ids: set[str],
    original_contents: dict[str, str],
) -> list[dict[str, Any]]:
    """Validate evidence gap, understudied area, and methodological gap items."""

    validated_items = []

    for item in items:
        source_ids = list(
            dict.fromkeys(item.related_source_ids)
        )

        if not _validate_related_source_ids(
            source_ids,
            valid_source_ids,
        ):
            continue

        evidence = _validate_gap_evidence(
            item.evidence,
            valid_source_ids,
            original_contents,
        )

        certainty = item.certainty

        if certainty == "observed_in_available_sources" and not evidence:
            certainty = "possible_gap"

        validated_items.append(
            {
                "title": item.title,
                "description": item.description,
                "reason": item.reason,
                "certainty": certainty,
                "related_source_ids": source_ids,
                "evidence": evidence,
            }
        )

    return validated_items


def _validate_recommendations(
    recommendations: list[FutureResearchRecommendation],
    validated_gap_titles: set[str],
) -> list[dict[str, Any]]:
    """Keep recommendations connected to validated research gaps."""

    validated_recommendations = []

    for recommendation in recommendations:
        related_titles = [
            title
            for title in recommendation.related_gap_titles
            if title in validated_gap_titles
        ]

        validated_recommendations.append(
            {
                "recommendation": recommendation.recommendation,
                "rationale": recommendation.rationale,
                "related_gap_titles": related_titles,
            }
        )

    return validated_recommendations


def detect_research_gaps_in_sources(
    state: dict[str, Any],
) -> dict[str, Any]:
    """
    Detect unanswered questions and potential research gaps.

    Uses one structured LLM call and validates source references
    and evidence quotations before returning results.
    """

    topic = str(state.get("topic", "")).strip()

    if not topic:
        raise ValueError(
            "Research topic is required for gap detection."
        )

    source_summaries = state.get("source_summaries", [])

    if not source_summaries:
        return {
            "unanswered_questions": [],
            "evidence_gaps": [],
            "understudied_areas": [],
            "methodological_gaps": [],
            "future_research_recommendations": [],
            "research_gap_count": 0,
            "unanswered_question_count": 0,
            "progress": 85,
            "current_stage": "research_gap_detection_completed",
        }

    prepared_sources, original_contents = _prepare_source_summaries(
        source_summaries
    )

    if not prepared_sources:
        raise ValueError(
            "No valid source summaries are available for gap detection."
        )

    valid_source_ids = {
        source["source_id"]
        for source in prepared_sources
    }

    findings = _prepare_findings(
        state.get("findings", [])
    )

    contradictions = _prepare_contradictions(
        state.get("contradictions", [])
    )

    prompt = RESEARCH_GAP_DETECTION_PROMPT.format(
        topic=topic,
        output_language=state.get("output_language", "english"),
        research_questions=json.dumps(
            state.get("research_questions", []),
            ensure_ascii=False,
        ),
        source_summaries=json.dumps(
            prepared_sources,
            ensure_ascii=False,
        ),
        findings=json.dumps(
            findings,
            ensure_ascii=False,
        ),
        contradictions=json.dumps(
            contradictions,
            ensure_ascii=False,
        ),
        common_themes=json.dumps(
            state.get("common_themes", []),
            ensure_ascii=False,
        ),
    )

    llm = _get_llm()

    structured_llm = llm.with_structured_output(
        ResearchGapAnalysis,
        method="json_mode",
    )

    try:
        analysis = structured_llm.invoke(prompt)

        if not isinstance(analysis, ResearchGapAnalysis):
            analysis = ResearchGapAnalysis.model_validate(analysis)

    except Exception as exc:
        raise RuntimeError(
            f"Research gap detection failed: {exc}"
        ) from exc

    unanswered_questions = _validate_unanswered_questions(
        analysis.unanswered_questions,
        valid_source_ids,
        original_contents,
    )

    evidence_gaps = _validate_gap_items(
        analysis.evidence_gaps,
        valid_source_ids,
        original_contents,
    )

    understudied_areas = _validate_gap_items(
        analysis.understudied_areas,
        valid_source_ids,
        original_contents,
    )

    methodological_gaps = _validate_gap_items(
        analysis.methodological_gaps,
        valid_source_ids,
        original_contents,
    )

    validated_gap_titles = {
        item["title"]
        for item in (
            evidence_gaps
            + understudied_areas
            + methodological_gaps
        )
    }

    future_research_recommendations = _validate_recommendations(
        analysis.future_research_recommendations,
        validated_gap_titles,
    )

    research_gap_count = (
        len(unanswered_questions)
        + len(evidence_gaps)
        + len(understudied_areas)
        + len(methodological_gaps)
    )

    return {
        "unanswered_questions": unanswered_questions,
        "evidence_gaps": evidence_gaps,
        "understudied_areas": understudied_areas,
        "methodological_gaps": methodological_gaps,
        "future_research_recommendations": (
            future_research_recommendations
        ),
        "research_gap_count": research_gap_count,
        "unanswered_question_count": len(
            unanswered_questions
        ),
        "progress": 85,
        "current_stage": "research_gap_detection_completed",
    }
