
import json
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.prompts.hypothesis import HYPOTHESIS_GENERATION_PROMPT
from app.schemas.hypothesis import (
    HypothesisAnalysis,
    ResearchHypothesis,
)


MAX_SOURCE_SUMMARIES = 20
MAX_FINDINGS = 12
MAX_CONTRADICTIONS = 8
MAX_RESEARCH_GAPS = 10
MAX_CONFIDENCE_ASSESSMENTS = 12

MAX_SOURCE_TEXT = 1000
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
    """Check whether a quotation exists in original source content."""

    if not quote or len(quote.strip()) < 10:
        return False

    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(extracted_content)

    return normalized_quote in normalized_content


def _prepare_source_summaries(
    source_summaries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Prepare compact source information and preserve original content."""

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

        key_points = source.get("key_points", [])

        if not isinstance(key_points, list):
            key_points = []

        prepared_sources.append(
            {
                "source_id": source_id,
                "title": str(source.get("title", ""))[:200],
                "summary": str(
                    source.get("summary", "")
                )[:MAX_SOURCE_TEXT],
                "key_points": [
                    str(item)[:250]
                    for item in key_points[:5]
                ],
                "evidence_quotes": [
                    str(item)[:MAX_EVIDENCE_QUOTE_LENGTH]
                    for item in evidence_quotes[:MAX_EVIDENCE_QUOTES]
                ],
                "limitations": [
                    str(item)[:300]
                    for item in limitations[:5]
                ],
            }
        )

    return prepared_sources, original_contents


def _prepare_findings(
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare compact research findings."""

    prepared_findings = []

    for finding in findings[:MAX_FINDINGS]:
        prepared_findings.append(
            {
                "finding": str(
                    finding.get("finding", "")
                )[:500],
                "explanation": str(
                    finding.get("explanation", "")
                )[:400],
                "verification_status": finding.get(
                    "verification_status",
                    "unverified",
                ),
                "verification_explanation": str(
                    finding.get("verification_explanation", "")
                )[:300],
                "supporting_source_ids": finding.get(
                    "supporting_source_ids",
                    finding.get("verified_source_ids", []),
                )[:10],
                "verified_source_ids": finding.get(
                    "verified_source_ids", []
                )[:10],
                "verification_confidence": finding.get(
                    "verification_confidence"
                ),
                "confidence": finding.get("confidence"),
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
                )[:250],
                "classification": contradiction.get(
                    "classification",
                    "insufficient_evidence",
                ),
                "classification_reason": str(
                    contradiction.get("classification_reason", "")
                )[:350],
                "position_a": str(
                    contradiction.get("position_a", "")
                )[:300],
                "position_a_source_ids": contradiction.get(
                    "position_a_source_ids", []
                )[:5],
                "position_b": str(
                    contradiction.get("position_b", "")
                )[:300],
                "position_b_source_ids": contradiction.get(
                    "position_b_source_ids", []
                )[:5],
                "explanation": str(
                    contradiction.get("explanation", "")
                )[:300],
            }
        )

    return prepared_contradictions


def _prepare_research_gaps(
    state: dict[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    """Prepare compact research gap information."""

    categories = (
        "unanswered_questions",
        "evidence_gaps",
        "understudied_areas",
        "methodological_gaps",
    )

    prepared = {}

    for category in categories:
        items = state.get(category, [])

        if not isinstance(items, list):
            items = []

        prepared[category] = []

        for item in items[:MAX_RESEARCH_GAPS]:
            if not isinstance(item, dict):
                continue

            prepared[category].append(
                {
                    "title": str(
                        item.get("title", item.get("question", ""))
                    )[:250],
                    "description": str(
                        item.get(
                            "description",
                            item.get("reason", ""),
                        )
                    )[:400],
                    "certainty": item.get(
                        "certainty",
                        "possible_gap",
                    ),
                    "related_source_ids": item.get(
                        "related_source_ids", []
                    )[:8],
                }
            )

    recommendations = state.get(
        "future_research_recommendations",
        [],
    )

    if not isinstance(recommendations, list):
        recommendations = []

    prepared["future_research_recommendations"] = [
        {
            "recommendation": str(
                item.get("recommendation", "")
            )[:400],
            "rationale": str(
                item.get("rationale", "")
            )[:300],
            "related_gap_titles": item.get(
                "related_gap_titles", []
            )[:5],
        }
        for item in recommendations[:MAX_RESEARCH_GAPS]
        if isinstance(item, dict)
    ]

    return prepared


def _prepare_confidence_assessments(
    assessments: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare compact finding-level confidence assessments."""

    prepared = []

    for assessment in assessments[:MAX_CONFIDENCE_ASSESSMENTS]:
        if not isinstance(assessment, dict):
            continue

        prepared.append(
            {
                "finding_index": assessment.get("finding_index"),
                "evidence_strength": assessment.get(
                    "evidence_strength"
                ),
                "agreement_level": assessment.get(
                    "agreement_level"
                ),
                "explanation": str(
                    assessment.get("explanation", "")
                )[:350],
                "limitations": [
                    str(item)[:200]
                    for item in assessment.get("limitations", [])[:4]
                ],
            }
        )

    return prepared


def _validate_evidence_items(
    evidence_items: list[Any],
    valid_source_ids: set[str],
    original_contents: dict[str, str],
) -> list[dict[str, str]]:
    """Validate evidence source IDs and exact original quotations."""

    validated = []
    seen = set()

    for evidence in evidence_items:
        source_id = str(
            getattr(evidence, "source_id", "")
        ).strip()

        quote = str(
            getattr(evidence, "quote", "")
        ).strip()

        if source_id not in valid_source_ids:
            continue

        if not _is_exact_evidence(
            quote,
            original_contents.get(source_id, ""),
        ):
            continue

        key = (
            source_id,
            _normalize_text(quote),
        )

        if key in seen:
            continue

        seen.add(key)

        validated.append(
            {
                "source_id": source_id,
                "quote": quote,
            }
        )

    return validated


def _validate_hypothesis(
    hypothesis: ResearchHypothesis,
    valid_source_ids: set[str],
    original_contents: dict[str, str],
) -> dict[str, Any]:
    """Validate evidence and calibrate hypothesis metadata."""

    supporting_evidence = _validate_evidence_items(
        hypothesis.supporting_evidence,
        valid_source_ids,
        original_contents,
    )

    contradicting_evidence = _validate_evidence_items(
        hypothesis.contradicting_evidence,
        valid_source_ids,
        original_contents,
    )

    has_support = bool(supporting_evidence)
    has_contradiction = bool(contradicting_evidence)

    if has_support and has_contradiction:
        evidence_status = "mixed"

    elif has_support:
        evidence_status = "supported"

    elif has_contradiction:
        evidence_status = "contested"

    else:
        evidence_status = "exploratory"

    confidence = hypothesis.confidence

    # Confidence must be recalibrated after evidence validation.
    if evidence_status == "exploratory":
        confidence = "insufficient"

    elif evidence_status == "contested":
        if confidence in {"high", "moderate"}:
            confidence = "low"

        elif confidence == "low":
            confidence = "very_low"

    elif evidence_status == "mixed":
        if confidence == "high":
            confidence = "moderate"

        elif confidence == "moderate":
            confidence = "low"

    elif evidence_status == "supported":
        if confidence == "high":
            confidence = "moderate"

    limitations = list(
        dict.fromkeys(hypothesis.limitations)
    )

    if evidence_status == "exploratory":
        limitations.append(
            "No exact supporting or contradicting source evidence "
            "was validated. This hypothesis requires further investigation."
        )

    elif evidence_status == "contested":
        limitations.append(
            "Validated source evidence challenges this hypothesis."
        )

    elif evidence_status == "mixed":
        limitations.append(
            "Both supporting and contradicting evidence exist."
        )

    return {
        "hypothesis": hypothesis.hypothesis,
        "hypothesis_type": hypothesis.hypothesis_type,
        "rationale": hypothesis.rationale,
        "supporting_evidence": supporting_evidence,
        "contradicting_evidence": contradicting_evidence,
        "evidence_status": evidence_status,
        "testability": hypothesis.testability,
        "testability_explanation": hypothesis.testability_explanation,
        "suggested_method": hypothesis.suggested_method,
        "required_data": hypothesis.required_data,
        "confidence": confidence,
        "limitations": list(dict.fromkeys(limitations))[:10],
    }


def _deduplicate_hypotheses(
    hypotheses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Remove duplicate or near-identical hypothesis statements."""

    unique_hypotheses = []
    seen = set()

    for hypothesis in hypotheses:
        normalized = _normalize_text(
            hypothesis["hypothesis"]
        )

        if normalized in seen:
            continue

        seen.add(normalized)
        unique_hypotheses.append(hypothesis)

    return unique_hypotheses


def generate_research_hypotheses(
    state: dict[str, Any],
) -> dict[str, Any]:
    """
    Generate research hypotheses from existing research analysis.

    Uses one structured Groq call. All returned evidence quotations
    are validated against original extracted source content.
    """

    topic = str(state.get("topic", "")).strip()

    if not topic:
        raise ValueError(
            "Research topic is required for hypothesis generation."
        )

    source_summaries = state.get("source_summaries", [])

    empty_result = {
        "hypotheses": [],
        "hypothesis_count": 0,
        "overall_hypothesis_assessment": (
            "No sufficiently grounded hypotheses could be generated."
        ),
        "hypothesis_generation_limitations": [
            "No usable source evidence was available."
        ],
        "current_stage": "hypothesis_generation_completed",
    }

    if not source_summaries:
        return empty_result

    prepared_sources, original_contents = _prepare_source_summaries(
        source_summaries
    )

    if not prepared_sources:
        return empty_result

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

    research_gaps = _prepare_research_gaps(state)

    confidence_assessments = _prepare_confidence_assessments(
        state.get("finding_confidence_assessments", [])
    )

    prompt = HYPOTHESIS_GENERATION_PROMPT.format(
        topic=topic,
        output_language=state.get(
            "output_language",
            "english",
        ),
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
        research_gaps=json.dumps(
            research_gaps,
            ensure_ascii=False,
        ),
        confidence_assessments=json.dumps(
            confidence_assessments,
            ensure_ascii=False,
        ),
        overall_confidence=state.get(
            "overall_confidence",
            "insufficient",
        ),
    )

    try:
        llm = _get_llm()

        structured_llm = llm.with_structured_output(
            HypothesisAnalysis,
            method="json_mode",
        )

        analysis = structured_llm.invoke(prompt)

        if not isinstance(analysis, HypothesisAnalysis):
            analysis = HypothesisAnalysis.model_validate(analysis)

    except Exception as exc:
        raise RuntimeError(
            f"Hypothesis generation failed: {exc}"
        ) from exc

    validated_hypotheses = [
        _validate_hypothesis(
            hypothesis,
            valid_source_ids,
            original_contents,
        )
        for hypothesis in analysis.hypotheses
    ]

    validated_hypotheses = _deduplicate_hypotheses(
        validated_hypotheses
    )

    return {
        "hypotheses": validated_hypotheses,
        "hypothesis_count": len(validated_hypotheses),
        "overall_hypothesis_assessment": (
            analysis.overall_assessment
        ),
        "hypothesis_generation_limitations": (
            analysis.generation_limitations
        ),
        "current_stage": "hypothesis_generation_completed",
    }
