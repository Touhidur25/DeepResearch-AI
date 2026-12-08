
import json
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.prompts.pros_cons import PROS_CONS_ANALYSIS_PROMPT
from app.schemas.pros_cons import (
    ProsConsAnalysis,
    ProsConsItem,
)


MAX_SOURCE_SUMMARIES = 10
MAX_FINDINGS = 10
MAX_CONTRADICTIONS = 5

MAX_SUMMARY_LENGTH = 700
MAX_SOURCE_ITEM_LENGTH = 300
MAX_EVIDENCE_QUOTE_LENGTH = 350

MAX_FINDING_LENGTH = 500
MAX_FINDING_EXPLANATION_LENGTH = 350
MAX_VERIFICATION_EXPLANATION_LENGTH = 250

MAX_CONTRADICTION_TOPIC_LENGTH = 160
MAX_CONTRADICTION_EXPLANATION_LENGTH = 300
MAX_CONTRADICTION_REASON_LENGTH = 200

MAX_COMMON_THEMES = 8
MAX_COMMON_THEME_LENGTH = 200


def _get_llm() -> ChatGroq:
    """Initialize the configured Groq chat model."""

    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")

    return ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )


def _normalize_text(value: str) -> str:
    """Normalize whitespace and case for evidence comparison."""

    return re.sub(r"\s+", " ", value).strip().casefold()


def _compact_list(
    values: Any,
    max_items: int,
    max_text_length: int,
) -> list[Any]:
    """Compact a list while preserving its original data structure."""

    if not isinstance(values, list):
        return []

    compacted = []

    for value in values[:max_items]:
        if isinstance(value, str):
            compacted.append(value[:max_text_length])

        elif isinstance(value, dict):
            compacted_item = {}

            for key, item_value in list(value.items())[:6]:
                if isinstance(item_value, str):
                    compacted_item[key] = item_value[
                        :max_text_length
                    ]

                elif isinstance(item_value, list):
                    compacted_item[key] = [
                        item[:max_text_length]
                        if isinstance(item, str)
                        else item
                        for item in item_value[:3]
                    ]

                elif isinstance(
                    item_value,
                    (int, float, bool),
                ) or item_value is None:
                    compacted_item[key] = item_value

            compacted.append(compacted_item)

    return compacted


def _prepare_source_summaries(
    source_summaries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Prepare compact source data and retain original content locally."""

    prepared_sources = []
    original_contents = {}

    for source in source_summaries[:MAX_SOURCE_SUMMARIES]:
        if not isinstance(source, dict):
            continue

        source_id = str(source.get("source_id", "")).strip()

        if not source_id or source_id in original_contents:
            continue

        extracted_content = str(
            source.get("extracted_content", "")
        )

        # Original content is retained only for evidence validation.
        # It is deliberately excluded from the LLM prompt.
        original_contents[source_id] = extracted_content

        prepared_sources.append(
            {
                "source_id": source_id,
                "summary": str(
                    source.get("summary", "")
                )[:MAX_SUMMARY_LENGTH],
                "key_points": _compact_list(
                    source.get("key_points"),
                    max_items=3,
                    max_text_length=MAX_SOURCE_ITEM_LENGTH,
                ),
                "important_claims": _compact_list(
                    source.get("important_claims"),
                    max_items=3,
                    max_text_length=MAX_SOURCE_ITEM_LENGTH,
                ),
                "evidence_quotes": _compact_list(
                    source.get("evidence_quotes"),
                    max_items=5,
                    max_text_length=MAX_EVIDENCE_QUOTE_LENGTH,
                ),
                "limitations": _compact_list(
                    source.get("limitations"),
                    max_items=3,
                    max_text_length=MAX_SOURCE_ITEM_LENGTH,
                ),
            }
        )

    return prepared_sources, original_contents


def _prepare_findings(
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare verified and partially supported findings."""

    prepared = []

    for finding in findings:
        if len(prepared) >= MAX_FINDINGS:
            break

        if not isinstance(finding, dict):
            continue

        verification_status = str(
            finding.get("verification_status", "")
        ).lower()

        if verification_status not in {
            "verified",
            "partially_supported",
            "conflicting",
        }:
            continue

        prepared.append(
            {
                "finding": str(
                    finding.get("finding", "")
                )[:MAX_FINDING_LENGTH],
                "explanation": str(
                    finding.get("explanation", "")
                )[:MAX_FINDING_EXPLANATION_LENGTH],
                "verification_status": verification_status,
                "verification_explanation": str(
                    finding.get("verification_explanation", "")
                )[:MAX_VERIFICATION_EXPLANATION_LENGTH],
                "verified_source_ids": (
                    finding.get("verified_source_ids", [])[:5]
                    if isinstance(
                        finding.get("verified_source_ids"), list
                    )
                    else []
                ),
                "unsupported_source_ids": (
                    finding.get("unsupported_source_ids", [])[:5]
                    if isinstance(
                        finding.get("unsupported_source_ids"), list
                    )
                    else []
                ),
                "verification_confidence": finding.get(
                    "verification_confidence"
                ),
            }
        )

    return prepared


def _prepare_contradictions(
    contradictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare compact contradiction information."""

    prepared = []

    for contradiction in contradictions[:MAX_CONTRADICTIONS]:
        if not isinstance(contradiction, dict):
            continue

        prepared.append(
            {
                "topic": str(
                    contradiction.get("topic", "")
                )[:MAX_CONTRADICTION_TOPIC_LENGTH],
                "explanation": str(
                    contradiction.get("explanation", "")
                )[:MAX_CONTRADICTION_EXPLANATION_LENGTH],
                "classification": contradiction.get(
                    "classification"
                ),
                "classification_reason": str(
                    contradiction.get("classification_reason", "")
                )[:MAX_CONTRADICTION_REASON_LENGTH],
                "position_a_source_ids": (
                    contradiction.get(
                        "position_a_source_ids", []
                    )[:5]
                    if isinstance(
                        contradiction.get("position_a_source_ids"), list
                    )
                    else []
                ),
                "position_b_source_ids": (
                    contradiction.get(
                        "position_b_source_ids", []
                    )[:5]
                    if isinstance(
                        contradiction.get("position_b_source_ids"), list
                    )
                    else []
                ),
            }
        )

    return prepared


def _validate_pros_cons_item(
    item: ProsConsItem,
    original_contents: dict[str, str],
) -> dict[str, Any] | None:
    """Validate declared source IDs and exact evidence quotations."""

    known_source_ids = set(original_contents)
    related_source_ids = set(item.related_source_ids)

    if not related_source_ids:
        return None

    if not related_source_ids.issubset(known_source_ids):
        return None

    validated_evidence = []
    evidence_source_ids = set()

    for evidence in item.evidence:
        source_id = evidence.source_id

        # Evidence must belong to a declared related source.
        if source_id not in related_source_ids:
            continue

        original_content = original_contents[source_id]

        normalized_quote = _normalize_text(evidence.quote)
        normalized_content = _normalize_text(original_content)

        if len(normalized_quote) < 10:
            continue

        if normalized_quote not in normalized_content:
            continue

        validated_evidence.append(
            {
                "source_id": source_id,
                "quote": evidence.quote,
            }
        )

        evidence_source_ids.add(source_id)

    if not validated_evidence:
        return None

    validated_source_ids = sorted(
        related_source_ids.intersection(evidence_source_ids)
    )

    if not validated_source_ids:
        return None

    return {
        "title": item.title,
        "explanation": item.explanation,
        "evidence_strength": item.evidence_strength,
        "context": item.context,
        "related_source_ids": validated_source_ids,
        "evidence": validated_evidence,
    }


def _validate_items(
    items: list[ProsConsItem],
    original_contents: dict[str, str],
) -> list[dict[str, Any]]:
    """Validate all items and reject unsupported entries."""

    validated_items = []

    for item in items:
        validated_item = _validate_pros_cons_item(
            item,
            original_contents,
        )

        if validated_item is not None:
            validated_items.append(validated_item)

    return validated_items


def _build_empty_result(topic: str) -> dict[str, Any]:
    """Return an empty analysis when no usable sources exist."""

    return {
        "pros": [],
        "cons": [],
        "limitations": [],
        "overall_assessment": (
            "There is insufficient source evidence to produce "
            "a reliable pros and cons analysis."
        ),
        "assessment_confidence": "insufficient",
        "pros_count": 0,
        "cons_count": 0,
        "progress": 90,
        "current_stage": "pros_cons_analysis_completed",
    }


def analyze_pros_and_cons(
    state: dict[str, Any],
) -> dict[str, Any]:
    """Analyze research advantages and disadvantages."""

    topic = str(state.get("topic", "")).strip()

    if not topic:
        raise ValueError("Research topic is required.")

    source_summaries = state.get("source_summaries", [])

    if not isinstance(source_summaries, list):
        source_summaries = []

    prepared_sources, original_contents = (
        _prepare_source_summaries(source_summaries)
    )

    if not prepared_sources:
        return _build_empty_result(topic)

    # Copy the list to avoid modifying the original graph state.
    verified_findings = state.get("verified_findings", [])

    if not isinstance(verified_findings, list):
        verified_findings = []

    findings = list(verified_findings)

    all_findings = state.get("findings", [])

    if isinstance(all_findings, list):
        existing_finding_texts = {
            str(item.get("finding", "")).strip()
            for item in findings
            if isinstance(item, dict)
        }

        for finding in all_findings:
            if not isinstance(finding, dict):
                continue

            status = str(
                finding.get("verification_status", "")
            ).lower()

            if status not in {
                "partially_supported",
                "conflicting",
            }:
                continue

            finding_text = str(
                finding.get("finding", "")
            ).strip()

            if finding_text in existing_finding_texts:
                continue

            findings.append(finding)
            existing_finding_texts.add(finding_text)

    prepared_findings = _prepare_findings(findings)

    contradictions = state.get("contradictions", [])

    if not isinstance(contradictions, list):
        contradictions = []

    prepared_contradictions = _prepare_contradictions(
        contradictions
    )

    common_themes = state.get("common_themes", [])

    prepared_common_themes = _compact_list(
        common_themes,
        max_items=MAX_COMMON_THEMES,
        max_text_length=MAX_COMMON_THEME_LENGTH,
    )

    prompt = PROS_CONS_ANALYSIS_PROMPT.format(
        topic=topic[:500],
        output_language=state.get(
            "output_language",
            "english",
        ),
        findings=json.dumps(
            prepared_findings,
            ensure_ascii=False,
        ),
        source_summaries=json.dumps(
            prepared_sources,
            ensure_ascii=False,
        ),
        contradictions=json.dumps(
            prepared_contradictions,
            ensure_ascii=False,
        ),
        common_themes=json.dumps(
            prepared_common_themes,
            ensure_ascii=False,
        ),
    )

    structured_llm = _get_llm().with_structured_output(
        ProsConsAnalysis,
        method="json_mode",
    )

    analysis = structured_llm.invoke(prompt)

    validated_pros = _validate_items(
        analysis.pros,
        original_contents,
    )

    validated_cons = _validate_items(
        analysis.cons,
        original_contents,
    )

    return {
        "pros": validated_pros,
        "cons": validated_cons,
        "limitations": analysis.limitations,
        "overall_assessment": analysis.overall_assessment,
        "assessment_confidence": analysis.assessment_confidence,
        "pros_count": len(validated_pros),
        "cons_count": len(validated_cons),
        "progress": 90,
        "current_stage": "pros_cons_analysis_completed",
    }
