
import json
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.prompts.follow_up_comparison import (
    FOLLOW_UP_COMPARISON_PROMPT,
)
from app.schemas.follow_up_comparison import (
    FollowUpComparisonResult,
)


def _normalize_text(value: str) -> str:
    return re.sub(
        r"\s+",
        " ",
        value,
    ).strip().casefold()


def _compact_text(
    value: Any,
    max_length: int = 2000,
) -> str:
    if not isinstance(value, str):
        return ""

    return " ".join(value.split())[:max_length]


def _is_exact_evidence(
    quote: str,
    source_content: str,
) -> bool:
    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(source_content)

    if len(normalized_quote) < 10:
        return False

    return normalized_quote in normalized_content


def _prepare_current_findings(
    state: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Independently validate current verified findings against
    the original extracted content of current research sources.
    """

    summaries = state.get("source_summaries") or []

    summary_map = {
        item.get("source_id"): item
        for item in summaries
        if isinstance(item, dict)
        and isinstance(item.get("source_id"), str)
    }

    findings = state.get("verified_findings") or []

    if not isinstance(findings, list):
        return [], []

    valid_findings = []
    source_evidence = {}

    for finding in findings:
        if not isinstance(finding, dict):
            continue

        if finding.get("verification_status") != "verified":
            continue

        finding_text = _compact_text(
            finding.get("finding"),
            2000,
        )

        if not finding_text:
            continue

        verified_source_ids = set(
            item
            for item in finding.get("verified_source_ids", [])
            if isinstance(item, str)
        )

        valid_evidence = []

        evidence_items = finding.get("evidence") or []

        if not isinstance(evidence_items, list):
            continue

        for evidence in evidence_items:
            if not isinstance(evidence, dict):
                continue

            source_id = evidence.get("source_id")
            quote = _compact_text(
                evidence.get("quote"),
                3000,
            )

            if (
                not isinstance(source_id, str)
                or source_id not in verified_source_ids
                or not quote
            ):
                continue

            source = summary_map.get(source_id)

            if not source:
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

            valid_evidence.append(
                {
                    "source_id": source_id,
                    "title": _compact_text(
                        source.get("title"),
                        300,
                    ),
                    "quote": quote,
                }
            )

            source_evidence[source_id] = {
                "source_id": source_id,
                "title": _compact_text(
                    source.get("title"),
                    300,
                ),
                "quotes": [],
            }

            if quote not in source_evidence[source_id]["quotes"]:
                source_evidence[source_id]["quotes"].append(
                    quote
                )

        if not valid_evidence:
            continue

        valid_findings.append(
            {
                "finding": finding_text,
                "explanation": _compact_text(
                    finding.get("explanation"),
                    1500,
                ),
                "verification_confidence": finding.get(
                    "verification_confidence",
                    "low",
                ),
                "evidence": valid_evidence,
            }
        )

    return valid_findings, list(source_evidence.values())


def _prepare_original_context(
    state: dict[str, Any],
) -> dict[str, Any]:
    context = state.get("follow_up_context") or {}

    if not isinstance(context, dict):
        return {}

    allowed_fields = (
        "original_topic",
        "verified_findings",
        "conclusions",
        "source_summaries",
        "unanswered_questions",
        "evidence_gaps",
        "methodological_gaps",
        "understudied_areas",
    )

    prepared = {}

    for field in allowed_fields:
        value = context.get(field)

        if isinstance(value, str):
            prepared[field] = _compact_text(
                value,
                1500,
            )

        elif isinstance(value, list):
            prepared_items = []

            for item in value[:12]:
                if isinstance(item, str):
                    text = _compact_text(item, 1500)

                    if text:
                        prepared_items.append(text)

                elif isinstance(item, dict):
                    normalized = {}

                    for key, item_value in item.items():
                        if isinstance(item_value, str):
                            text = _compact_text(
                                item_value,
                                1500,
                            )

                            if text:
                                normalized[str(key)] = text

                        elif isinstance(
                            item_value,
                            (int, float, bool),
                        ):
                            normalized[str(key)] = item_value

                    if normalized:
                        prepared_items.append(normalized)

            prepared[field] = prepared_items

    return prepared


def _prepare_remaining_questions(
    state: dict[str, Any],
) -> list[str]:
    questions = state.get("unanswered_questions") or []

    if not isinstance(questions, list):
        return []

    prepared = []

    for item in questions[:20]:
        if isinstance(item, str):
            question = _compact_text(item, 1000)

        elif isinstance(item, dict):
            question = _compact_text(
                item.get("question")
                or item.get("description")
                or item.get("title"),
                1000,
            )

        else:
            continue

        if question:
            prepared.append(question)

    return prepared


def _normalize_indices(
    indices: list[int],
    maximum: int,
) -> list[int]:
    valid_indices = []

    for index in indices:
        if (
            isinstance(index, int)
            and not isinstance(index, bool)
            and 0 <= index < maximum
            and index not in valid_indices
        ):
            valid_indices.append(index)

    return valid_indices


def compare_follow_up_research(
    state: dict[str, Any],
) -> dict[str, Any]:
    """
    Compare original research with current follow-up findings.

    Current evidence is independently checked against extracted
    source content before it can be used in the comparison.
    """

    empty_result = {
        "follow_up_comparison": {
            "new_findings": [],
            "conclusion_assessments": [],
            "remaining_questions": [],
            "overall_summary": (
                "Follow-up comparison could not be completed."
            ),
            "limitations": [],
        },
        "follow_up_comparison_completed": False,
        "follow_up_comparison_error": "",
    }

    if not state.get("is_follow_up", False):
        return {
            "follow_up_comparison": {},
            "follow_up_comparison_completed": False,
            "follow_up_comparison_error": "",
        }

    original_context = _prepare_original_context(state)

    if not original_context:
        empty_result["follow_up_comparison_error"] = (
            "Original research context is unavailable."
        )
        return empty_result

    current_findings, current_source_evidence = (
        _prepare_current_findings(state)
    )

    remaining_questions = _prepare_remaining_questions(
        state
    )

    if not current_findings:
        return {
            "follow_up_comparison": {
                "new_findings": [],
                "conclusion_assessments": [],
                "remaining_questions": remaining_questions,
                "overall_summary": (
                    "No current verified findings with valid "
                    "source evidence were available for comparison."
                ),
                "limitations": [
                    "The follow-up task did not provide usable "
                    "verified findings with exact source evidence."
                ],
            },
            "follow_up_comparison_completed": True,
            "follow_up_comparison_error": "",
        }

    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        empty_result["follow_up_comparison_error"] = (
            "GROQ_API_KEY is not configured."
        )
        return empty_result

    llm = ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )

    comparison_chain = (
        FOLLOW_UP_COMPARISON_PROMPT
        | llm.with_structured_output(
            FollowUpComparisonResult,
            method="json_mode",
        )
    )

    try:
        result = comparison_chain.invoke(
            {
                "topic": _compact_text(
                    state.get("topic"),
                    1000,
                ),
                "original_context": json.dumps(
                    original_context,
                    ensure_ascii=False,
                    default=str,
                )[:12000],
                "current_findings": json.dumps(
                    current_findings,
                    ensure_ascii=False,
                    default=str,
                )[:12000],
                "current_source_evidence": json.dumps(
                    current_source_evidence,
                    ensure_ascii=False,
                    default=str,
                )[:10000],
                "remaining_questions": json.dumps(
                    remaining_questions,
                    ensure_ascii=False,
                    default=str,
                ),
            }
        )

        new_indices = _normalize_indices(
            result.new_finding_indices,
            len(current_findings),
        )

        new_findings = [
            {
                "finding": current_findings[index]["finding"],
                "explanation": current_findings[index][
                    "explanation"
                ],
                "verification_confidence": (
                    current_findings[index][
                        "verification_confidence"
                    ]
                ),
                "evidence": current_findings[index]["evidence"],
            }
            for index in new_indices
        ]

        conclusion_assessments = []

        original_conclusions = original_context.get(
            "conclusions",
            [],
        )

        for assessment in result.conclusion_assessments:
            original_conclusion = _compact_text(
                assessment.original_conclusion,
                2000,
            )

            if not original_conclusion:
                continue

            related_indices = _normalize_indices(
                assessment.related_finding_indices,
                len(current_findings),
            )

            conclusion_assessments.append(
                {
                    "original_conclusion": original_conclusion,
                    "status": assessment.status,
                    "explanation": _compact_text(
                        assessment.explanation,
                        3000,
                    ),
                    "related_findings": [
                        {
                            "finding": current_findings[index][
                                "finding"
                            ],
                            "evidence": current_findings[index][
                                "evidence"
                            ],
                        }
                        for index in related_indices
                    ],
                }
            )

        limitations = [
            _compact_text(item, 1000)
            for item in result.limitations[:30]
            if isinstance(item, str) and item.strip()
        ]

        if not original_conclusions:
            limitations.append(
                "The original research did not provide explicit "
                "conclusions for assessment."
            )

        return {
            "follow_up_comparison": {
                "new_findings": new_findings,
                "conclusion_assessments": conclusion_assessments,
                "remaining_questions": remaining_questions,
                "overall_summary": _compact_text(
                    result.overall_summary,
                    5000,
                ),
                "limitations": limitations,
            },
            "follow_up_comparison_completed": True,
            "follow_up_comparison_error": "",
        }

    except Exception:
        return {
            "follow_up_comparison": {
                "new_findings": [],
                "conclusion_assessments": [],
                "remaining_questions": remaining_questions,
                "overall_summary": (
                    "The follow-up comparison could not be "
                    "generated. Current research findings "
                    "remain available independently."
                ),
                "limitations": [
                    "Comparison generation failed. "
                    "No unsupported comparison claims were returned."
                ],
            },
            "follow_up_comparison_completed": False,
            "follow_up_comparison_error": (
                "Follow-up comparison generation failed."
            ),
        }
