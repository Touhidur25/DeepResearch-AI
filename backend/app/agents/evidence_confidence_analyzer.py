
import json
import re
from typing import Any
from urllib.parse import urlparse

from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.evidence_confidence import (
    EVIDENCE_CONFIDENCE_PROMPT,
)
from app.schemas.evidence_confidence import (
    EvidenceConfidenceInterpretationBatch,
)


MAX_FINDINGS = 15
MAX_EVIDENCE_PER_FINDING = 6
MAX_QUOTE_LENGTH = 300
MAX_FINDING_LENGTH = 500
MAX_EXPLANATION_LENGTH = 300
MAX_SOURCE_QUALITY_ITEMS = 30
MAX_CONTRADICTIONS = 8


def _get_llm():
    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    return ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )


def _normalize_text(value: str) -> str:
    return re.sub(
        r"\s+",
        " ",
        value,
    ).strip().casefold()


def _compact_text(
    value: str,
    max_length: int,
) -> str:
    value = re.sub(
        r"\s+",
        " ",
        value,
    ).strip()

    if len(value) <= max_length:
        return value

    return value[:max_length].rsplit(
        " ",
        1,
    )[0]


def _is_exact_evidence(
    quote: str,
    source_content: str,
) -> bool:
    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(source_content)

    if len(normalized_quote) < 10:
        return False

    return normalized_quote in normalized_content


def _get_source_quality_score(
    source: dict[str, Any],
) -> float | None:
    """
    Calculate a source quality score from available assessment fields.

    This is a heuristic, not an independently verified source rating.
    """

    score_fields = [
        "relevance_score",
        "authority_score",
        "content_quality_score",
        "evidence_quality_score",
    ]

    available_scores = []

    for field in score_fields:
        value = source.get(field)

        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and 0.0 <= value <= 1.0
        ):
            available_scores.append(float(value))

    if available_scores:
        return sum(available_scores) / len(available_scores)

    credibility_score = source.get("credibility_score")

    if (
        isinstance(credibility_score, (int, float))
        and not isinstance(credibility_score, bool)
        and 0.0 <= credibility_score <= 1.0
    ):
        return float(credibility_score)

    return None


def _get_source_domain(source: dict[str, Any]) -> str:
    url = source.get("url", "")

    if not isinstance(url, str) or not url.strip():
        return ""

    try:
        hostname = urlparse(url).hostname or ""
        hostname = hostname.casefold().strip(".")

        if hostname.startswith("www."):
            hostname = hostname[4:]

        return hostname

    except ValueError:
        return ""


def _prepare_source_map(
    state: ResearchState,
) -> dict[str, dict[str, Any]]:
    """
    Merge source summaries and source assessments by source ID.
    """

    source_map = {}

    for source in state.get("source_summaries") or []:
        source_id = source.get("source_id")

        if not source_id:
            continue

        source_map[source_id] = {
            **source,
        }

    for source in state.get("assessed_sources") or []:
        source_id = source.get("source_id")

        if not source_id:
            continue

        existing = source_map.get(source_id, {})

        source_map[source_id] = {
            **existing,
            **source,
        }

    return source_map


def _prepare_finding(
    finding: dict[str, Any],
    source_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Validate finding evidence against original extracted content.

    Verified, partially supported, and conflicting findings may
    contribute validated supporting evidence.

    Unsupported findings cannot contribute evidence.
    """

    verification_status = finding.get(
        "verification_status",
        "unsupported",
    )

    allowed_statuses = {
        "verified",
        "partially_supported",
        "conflicting",
    }

    if verification_status in allowed_statuses:
        declared_verified_ids = set(
            finding.get("verified_source_ids") or []
        )
    else:
        declared_verified_ids = set()

    valid_evidence = []
    valid_source_ids = set()

    for item in finding.get("evidence") or []:
        source_id = item.get("source_id", "")
        quote = item.get("quote", "")

        if source_id not in declared_verified_ids:
            continue

        source = source_map.get(source_id)

        if not source or not isinstance(quote, str):
            continue

        original_content = source.get(
            "extracted_content",
            "",
        )

        if not isinstance(original_content, str):
            continue

        if not _is_exact_evidence(
            quote,
            original_content,
        ):
            continue

        if source_id in valid_source_ids:
            continue

        valid_source_ids.add(source_id)

        valid_evidence.append(
            {
                "source_id": source_id,
                "quote": _compact_text(
                    quote,
                    MAX_QUOTE_LENGTH,
                ),
            }
        )

        if len(valid_evidence) >= MAX_EVIDENCE_PER_FINDING:
            break

    return {
        "finding": _compact_text(
            str(finding.get("finding", "")),
            MAX_FINDING_LENGTH,
        ),
        "explanation": _compact_text(
            str(finding.get("explanation", "")),
            MAX_EXPLANATION_LENGTH,
        ),
        "verification_status": verification_status,
        "verified_source_ids": sorted(valid_source_ids),
        "evidence": valid_evidence,
    }


def _prepare_source_quality(
    source_ids: set[str],
    source_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    prepared = []

    for source_id in sorted(source_ids):
        source = source_map.get(source_id, {})

        prepared.append(
            {
                "source_id": source_id,
                "domain": _get_source_domain(source),
                "category": source.get(
                    "source_category",
                    source.get("category", "unknown"),
                ),
                "quality_score": _get_source_quality_score(
                    source
                ),
            }
        )

        if len(prepared) >= MAX_SOURCE_QUALITY_ITEMS:
            break

    return prepared


def _find_related_contradictions(
    source_ids: set[str],
    contradictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    related = []

    if not source_ids:
        return related

    for item in contradictions:
        position_a_ids = set(
            item.get("position_a_source_ids") or []
        )

        position_b_ids = set(
            item.get("position_b_source_ids") or []
        )

        contradiction_source_ids = (
            position_a_ids | position_b_ids
        )

        if not source_ids.intersection(
            contradiction_source_ids
        ):
            continue

        related.append(
            {
                "topic": _compact_text(
                    str(item.get("topic", "")),
                    160,
                ),
                "classification": item.get(
                    "classification",
                    "insufficient_evidence",
                ),
                "classification_reason": _compact_text(
                    str(
                        item.get(
                            "classification_reason",
                            "",
                        )
                    ),
                    200,
                ),
                "source_ids": sorted(
                    contradiction_source_ids
                ),
            }
        )

        if len(related) >= MAX_CONTRADICTIONS:
            break

    return related


def _calibrate_confidence(
    verification_status: str,
    source_ids: list[str],
    source_quality: list[dict[str, Any]],
    related_contradictions: list[dict[str, Any]],
) -> tuple[int, str]:
    """
    Deterministic confidence heuristic.

    The score is an internal evidence-support index, not a statistical
    probability or scientific confidence interval.

    Partially supported findings are capped at moderate confidence.
    Conflicting findings are capped at low confidence.
    Unsupported findings remain insufficient.
    """

    allowed_statuses = {
        "verified",
        "partially_supported",
        "conflicting",
    }

    if (
        verification_status not in allowed_statuses
        or not source_ids
    ):
        return 0, "insufficient"

    unique_source_ids = set(source_ids)

    source_count = len(unique_source_ids)

    if verification_status == "verified":
        score = 35
        maximum_score = 100

    elif verification_status == "partially_supported":
        score = 25
        maximum_score = 59

    else:
        score = 20
        maximum_score = 39

    # Supporting source coverage.
    score += min(source_count, 4) * 5

    # Source quality.
    quality_values = [
        item["quality_score"]
        for item in source_quality
        if isinstance(item.get("quality_score"), (int, float))
        and not isinstance(item.get("quality_score"), bool)
    ]

    if quality_values:
        average_quality = (
            sum(quality_values) / len(quality_values)
        )

        score += round(average_quality * 20)

    # Independent publisher/domain coverage.
    domains = {
        item["domain"]
        for item in source_quality
        if item.get("source_id") in unique_source_ids
        and item.get("domain")
    }

    independent_count = len(domains)

    score += min(independent_count, 3) * 5

    # Relevant contradictions reduce confidence.
    direct_contradictions = sum(
        item.get("classification") == "direct_contradiction"
        for item in related_contradictions
    )

    contextual_differences = sum(
        item.get("classification") == "contextual_difference"
        for item in related_contradictions
    )

    insufficient_contradictions = sum(
        item.get("classification") == "insufficient_evidence"
        for item in related_contradictions
    )

    score -= min(direct_contradictions * 15, 30)
    score -= min(contextual_differences * 5, 10)
    score -= min(insufficient_contradictions * 3, 6)

    score = max(
        0,
        min(maximum_score, score),
    )

    if score >= 85:
        level = "very_high"
    elif score >= 70:
        level = "high"
    elif score >= 55:
        level = "moderate"
    elif score >= 40:
        level = "low"
    else:
        level = "very_low"

    return score, level


def _fallback_evidence_strength(
    source_count: int,
    source_quality: list[dict[str, Any]],
) -> str:
    if source_count == 0:
        return "insufficient"

    quality_values = [
        item["quality_score"]
        for item in source_quality
        if isinstance(item.get("quality_score"), (int, float))
        and not isinstance(item.get("quality_score"), bool)
    ]

    average_quality = (
        sum(quality_values) / len(quality_values)
        if quality_values
        else None
    )

    if (
        source_count >= 3
        and average_quality is not None
        and average_quality >= 0.7
    ):
        return "strong"

    if source_count >= 2:
        return "moderate"

    return "limited"


def _build_empty_result(
    message: str,
) -> dict[str, Any]:
    return {
        "finding_confidence_assessments": [],
        "overall_evidence_summary": message,
        "overall_confidence": "insufficient",
        "evidence_limitations": [message],
        "confidence_assessment_count": 0,
        "progress": 100,
        "current_stage": "evidence_confidence_analysis_completed",
    }


def analyze_evidence_confidence(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Evaluate evidence quality and calibrate confidence for findings.
    """

    findings = state.get("findings") or []

    if not findings:
        return _build_empty_result(
            "No research findings are available for confidence analysis."
        )

    source_map = _prepare_source_map(state)

    prepared_findings = []

    for finding in findings[:MAX_FINDINGS]:
        prepared = _prepare_finding(
            finding,
            source_map,
        )

        prepared_findings.append(prepared)

    if not prepared_findings:
        return _build_empty_result(
            "No findings could be prepared for evidence analysis."
        )

    all_source_ids = {
        source_id
        for finding in prepared_findings
        for source_id in finding["verified_source_ids"]
    }

    source_quality = _prepare_source_quality(
        all_source_ids,
        source_map,
    )

    contradictions = state.get("contradictions") or []

    contradiction_input = [
        {
            "topic": _compact_text(
                str(item.get("topic", "")),
                160,
            ),
            "classification": item.get(
                "classification",
                "insufficient_evidence",
            ),
            "classification_reason": _compact_text(
                str(
                    item.get(
                        "classification_reason",
                        "",
                    )
                ),
                200,
            ),
            "position_a_source_ids": item.get(
                "position_a_source_ids",
                [],
            ),
            "position_b_source_ids": item.get(
                "position_b_source_ids",
                [],
            ),
        }
        for item in contradictions[:MAX_CONTRADICTIONS]
    ]

    findings_input = [
        {
            "finding_index": index,
            **finding,
        }
        for index, finding in enumerate(prepared_findings)
    ]

    if not all_source_ids:
        interpretations = {}

    else:
        llm = _get_llm()

        interpretation_chain = (
            EVIDENCE_CONFIDENCE_PROMPT
            | llm.with_structured_output(
                EvidenceConfidenceInterpretationBatch,
                method="json_mode",
            )
        )

        interpretation_result = interpretation_chain.invoke(
            {
                "topic": state.get("topic", ""),
                "findings_json": json.dumps(
                    findings_input,
                    ensure_ascii=False,
                ),
                "source_quality_json": json.dumps(
                    source_quality,
                    ensure_ascii=False,
                ),
                "contradictions_json": json.dumps(
                    contradiction_input,
                    ensure_ascii=False,
                ),
            }
        )

        interpretations = {
            item.finding_index: item
            for item in interpretation_result.assessments
            if item.finding_index < len(prepared_findings)
        }

    assessments = []

    for index, finding in enumerate(prepared_findings):
        source_ids = finding["verified_source_ids"]

        finding_contradictions = _find_related_contradictions(
            set(source_ids),
            contradictions,
        )

        finding_source_quality = [
            item
            for item in source_quality
            if item["source_id"] in set(source_ids)
        ]

        confidence_score, confidence_level = (
            _calibrate_confidence(
                verification_status=finding[
                    "verification_status"
                ],
                source_ids=source_ids,
                source_quality=finding_source_quality,
                related_contradictions=finding_contradictions,
            )
        )

        interpretation = interpretations.get(index)

        evidence_strength = (
            interpretation.evidence_strength
            if interpretation
            else _fallback_evidence_strength(
                len(source_ids),
                finding_source_quality,
            )
        )

        agreement_level = (
            interpretation.agreement_level
            if interpretation
            else "unclear"
        )

        explanation = (
            interpretation.explanation
            if interpretation
            else (
                "No qualitative interpretation was available. "
                "Confidence was determined from validated evidence "
                "and deterministic source assessment."
            )
        )

        limitations = (
            list(interpretation.limitations)
            if interpretation
            else []
        )

        if not source_ids:
            limitations.append(
                "No verified evidence quotations were available."
            )

        if finding["verification_status"] == "partially_supported":
            limitations.append(
                "Only part of the finding is supported by validated "
                "evidence. Confidence is capped at moderate."
            )

        elif finding["verification_status"] == "conflicting":
            limitations.append(
                "The finding has conflicting support. Confidence "
                "is capped at low."
            )

        elif finding["verification_status"] == "unsupported":
            limitations.append(
                "The finding has no verified supporting evidence."
            )

        if (
            not any(
                item.get("domain")
                for item in finding_source_quality
            )
            and source_ids
        ):
            limitations.append(
                "Publisher independence could not be fully assessed."
            )

        assessments.append(
            {
                "finding": finding["finding"],
                "verification_status": finding[
                    "verification_status"
                ],
                "confidence_score": confidence_score,
                "confidence_level": confidence_level,
                "evidence_strength": evidence_strength,
                "agreement_level": agreement_level,
                "supporting_source_count": len(source_ids),
                "supporting_source_ids": source_ids,
                "evidence": finding["evidence"],
                "source_quality": finding_source_quality,
                "related_contradictions": finding_contradictions,
                "explanation": explanation,
                "limitations": list(dict.fromkeys(limitations)),
            }
        )

    level_order = {
        "very_high": 5,
        "high": 4,
        "moderate": 3,
        "low": 2,
        "very_low": 1,
        "insufficient": 0,
    }

    # Include insufficient findings in the overall calculation.
    confidence_levels = [
        item["confidence_level"]
        for item in assessments
    ]

    if not confidence_levels or all(
        level == "insufficient"
        for level in confidence_levels
    ):
        overall_confidence = "insufficient"

    else:
        average_level = sum(
            level_order[level]
            for level in confidence_levels
        ) / len(confidence_levels)

        if average_level >= 4.5:
            overall_confidence = "very_high"
        elif average_level >= 3.5:
            overall_confidence = "high"
        elif average_level >= 2.5:
            overall_confidence = "moderate"
        elif average_level >= 1.5:
            overall_confidence = "low"
        else:
            overall_confidence = "very_low"

    evidence_limitations = list(
        dict.fromkeys(
            limitation
            for item in assessments
            for limitation in item["limitations"]
        )
    )

    overall_evidence_summary = (
        f"Evaluated {len(assessments)} research findings. "
        f"{sum(item['supporting_source_count'] for item in assessments)} "
        "validated finding-source relationships were available. "
        f"Overall calibrated confidence: {overall_confidence}. "
        "Confidence scores are heuristic evidence-support indices, "
        "not statistical probabilities."
    )

    return {
        "finding_confidence_assessments": assessments,
        "overall_evidence_summary": overall_evidence_summary,
        "overall_confidence": overall_confidence,
        "evidence_limitations": evidence_limitations,
        "confidence_assessment_count": len(assessments),
        "progress": 100,
        "current_stage": "evidence_confidence_analysis_completed",
    }
