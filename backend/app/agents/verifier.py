
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.fact_verification import FACT_VERIFICATION_PROMPT
from app.schemas.fact_verification import FactVerificationResult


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


def _is_exact_evidence(
    quote: str,
    source_content: str,
) -> bool:
    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(source_content)

    if len(normalized_quote) < 10:
        return False

    return normalized_quote in normalized_content


def _calibrate_verification_confidence(
    supported_source_ids: list[str],
) -> str:
    """
    Evidence-count heuristic.

    This is not a statistical confidence calculation.
    """

    count = len(set(supported_source_ids))

    if count >= 3:
        return "high"

    if count == 2:
        return "medium"

    return "low"


def _prepare_finding_evidence(
    finding: dict[str, Any],
    summary_map: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], set[str]]:
    """
    Validate every evidence quote against original extracted
    content before sending it to the LLM.
    """

    valid_evidence = []
    invalid_source_ids = set()

    for evidence in finding.get("evidence", []):
        source_id = evidence.get("source_id", "")
        quote = evidence.get("quote", "")

        source = summary_map.get(source_id)

        if not source or not quote:
            if source_id:
                invalid_source_ids.add(source_id)
            continue

        original_content = source.get(
            "extracted_content",
            "",
        )

        if not _is_exact_evidence(
            quote,
            original_content,
        ):
            invalid_source_ids.add(source_id)
            continue

        valid_evidence.append(
            {
                "source_id": source_id,
                "title": source.get("title", ""),
                "summary": source.get("summary", ""),
                "quote": quote,
            }
        )

    return valid_evidence, invalid_source_ids


def _determine_status(
    model_status: str,
    supported_ids: set[str],
    unsupported_ids: set[str],
) -> str:
    """
    Reconcile the model's classification with validated IDs.
    """

    if (
        model_status == "conflicting"
        and supported_ids
        and unsupported_ids
    ):
        return "conflicting"

    if supported_ids and unsupported_ids:
        return "partially_supported"

    if supported_ids:
        return "verified"

    return "unsupported"


def _verify_single_finding(
    finding: dict[str, Any],
    summary_map: dict[str, dict[str, Any]],
    verification_chain,
    topic: str,
) -> dict[str, Any]:
    valid_evidence, invalid_source_ids = (
        _prepare_finding_evidence(
            finding,
            summary_map,
        )
    )

    original_source_ids = set(
        finding.get("supporting_source_ids", [])
    )

    evidence_source_ids = {
        item["source_id"]
        for item in valid_evidence
    }

    if not valid_evidence:
        return {
            **finding,
            "verification_status": "unsupported",
            "verification_explanation": (
                "No evidence quotation could be verified "
                "against the original extracted source content."
            ),
            "verified_source_ids": [],
            "unsupported_source_ids": sorted(
                original_source_ids | invalid_source_ids
            ),
            "verification_confidence": "low",
        }

    result = verification_chain.invoke(
        {
            "topic": topic,
            "finding": finding.get("finding", ""),
            "finding_explanation": finding.get(
                "explanation",
                "",
            ),
            "evidence": valid_evidence,
        }
    )

    supported_ids = (
        set(result.supported_source_ids)
        & evidence_source_ids
    )

    unsupported_ids = (
        set(result.unsupported_source_ids)
        & evidence_source_ids
    )

    # Any evidence source omitted by the model is treated
    # conservatively as unsupported.
    unclassified_ids = (
        evidence_source_ids
        - supported_ids
        - unsupported_ids
    )

    unsupported_ids.update(unclassified_ids)
    unsupported_ids.update(invalid_source_ids)

    # Sources declared by the original finding but without
    # usable evidence cannot count as verified.
    unsupported_ids.update(
        original_source_ids - evidence_source_ids
    )

    status = _determine_status(
        result.status,
        supported_ids,
        unsupported_ids,
    )

    verified_source_ids = sorted(supported_ids)
    final_unsupported_ids = sorted(unsupported_ids)

    verification_confidence = (
        _calibrate_verification_confidence(
            verified_source_ids
        )
    )

    return {
        **finding,
        "verification_status": status,
        "verification_explanation": result.explanation,
        "verified_source_ids": verified_source_ids,
        "unsupported_source_ids": final_unsupported_ids,
        "verification_confidence": verification_confidence,
    }


def verify_research_findings(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Verify all research findings using original source evidence.
    """

    findings = state.get("findings") or []
    summaries = state.get("source_summaries") or []

    summary_map = {
        item["source_id"]: item
        for item in summaries
    }

    if not findings:
        return {
            "findings": [],
            "verified_findings": [],
            "verification_count": 0,
            "verified_finding_count": 0,
            "partially_supported_finding_count": 0,
            "unsupported_finding_count": 0,
            "conflicting_finding_count": 0,
            "progress": 75,
            "current_stage": "fact_verification_completed",
        }

    llm = _get_llm()

    verification_chain = (
        FACT_VERIFICATION_PROMPT
        | llm.with_structured_output(
            FactVerificationResult,
            method="json_mode",
        )
    )

    verified_results = []

    for finding in findings:
        result = _verify_single_finding(
            finding=finding,
            summary_map=summary_map,
            verification_chain=verification_chain,
            topic=state.get("topic", ""),
        )

        verified_results.append(result)

    verified_findings = [
        item
        for item in verified_results
        if item["verification_status"] == "verified"
    ]

    partially_supported_count = sum(
        item["verification_status"] == "partially_supported"
        for item in verified_results
    )

    unsupported_count = sum(
        item["verification_status"] == "unsupported"
        for item in verified_results
    )

    conflicting_count = sum(
        item["verification_status"] == "conflicting"
        for item in verified_results
    )

    return {
        "findings": verified_results,
        "verified_findings": verified_findings,
        "verification_count": len(verified_results),
        "verified_finding_count": len(verified_findings),
        "partially_supported_finding_count": (
            partially_supported_count
        ),
        "unsupported_finding_count": unsupported_count,
        "conflicting_finding_count": conflicting_count,
        "progress": 75,
        "current_stage": "fact_verification_completed",
    }
