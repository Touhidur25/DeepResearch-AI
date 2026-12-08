
import json
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.prompts.debate import (
    CON_DEBATE_PROMPT,
    DEBATE_JUDGE_PROMPT,
    DEBATE_REBUTTAL_PROMPT,
    PRO_DEBATE_PROMPT,
)
from app.schemas.debate import (
    DebateJudgeResult,
    DebateRebuttalResult,
    DebateSideResult,
)


MAX_CONTEXT_SOURCES = 12
MAX_CONTEXT_FINDINGS = 8
MAX_CONTEXT_CONTRADICTIONS = 4

MAX_SOURCE_SUMMARY_LENGTH = 350
MAX_FINDING_LENGTH = 250
MAX_QUOTE_LENGTH = 220


def _get_llm():
    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    return ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.2,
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
    if not isinstance(value, str):
        return ""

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


def _build_research_context(
    research_result: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """
    Build compact context for debate agents.

    Original extracted content is retained locally for
    evidence validation and is never sent in full to the LLM.
    """

    summaries = research_result.get(
        "source_summaries",
        [],
    ) or []

    summary_map = {
        item["source_id"]: item
        for item in summaries
        if isinstance(item, dict)
        and item.get("source_id")
    }

    compact_sources = []

    for item in summaries[:MAX_CONTEXT_SOURCES]:
        compact_sources.append(
            {
                "source_id": item["source_id"],
                "title": _compact_text(
                    item.get("title", ""),
                    150,
                ),
                "url": _compact_text(
                    item.get("url", ""),
                    300,
                ),
                "summary": _compact_text(
                    item.get("summary", ""),
                    MAX_SOURCE_SUMMARY_LENGTH,
                ),
                "credibility_score": item.get(
                    "credibility_score"
                ),
                "source_category": item.get(
                    "source_category",
                    "unknown",
                ),
                "evidence_quotes": [
                    _compact_text(
                        quote,
                        MAX_QUOTE_LENGTH,
                    )
                    for quote in item.get(
                        "evidence_quotes",
                        [],
                    )[:2]
                    if isinstance(quote, str)
                ],
            }
        )

    verified_findings = (
        research_result.get("verified_findings")
        or []
    )

    compact_findings = []

    for item in verified_findings[:MAX_CONTEXT_FINDINGS]:
        evidence = []

        for entry in item.get("evidence", [])[:2]:
            evidence.append(
                {
                    "source_id": entry.get("source_id"),
                    "quote": _compact_text(
                        entry.get("quote", ""),
                        MAX_QUOTE_LENGTH,
                    ),
                }
            )

        compact_findings.append(
            {
                "finding": _compact_text(
                    item.get("finding", ""),
                    MAX_FINDING_LENGTH,
                ),
                "explanation": _compact_text(
                    item.get("explanation", ""),
                    MAX_FINDING_LENGTH,
                ),
                "confidence": item.get("confidence"),
                "verification_status": item.get(
                    "verification_status",
                ),
                "evidence": evidence,
            }
        )

    contradictions = (
        research_result.get("contradictions")
        or []
    )

    compact_contradictions = []

    for item in contradictions[:MAX_CONTEXT_CONTRADICTIONS]:
        compact_contradictions.append(
            {
                "topic": _compact_text(
                    item.get("topic", ""),
                    150,
                ),
                "classification": item.get(
                    "classification"
                ),
                "classification_reason": _compact_text(
                    item.get("classification_reason", ""),
                    MAX_FINDING_LENGTH,
                ),
                "position_a": _compact_text(
                    item.get("position_a", ""),
                    MAX_FINDING_LENGTH,
                ),
                "position_b": _compact_text(
                    item.get("position_b", ""),
                    MAX_FINDING_LENGTH,
                ),
                "position_a_evidence": [
                    {
                        "source_id": entry.get("source_id"),
                        "quote": _compact_text(
                            entry.get("quote", ""),
                            MAX_QUOTE_LENGTH,
                        ),
                    }
                    for entry in item.get(
                        "position_a_evidence",
                        [],
                    )[:1]
                ],
                "position_b_evidence": [
                    {
                        "source_id": entry.get("source_id"),
                        "quote": _compact_text(
                            entry.get("quote", ""),
                            MAX_QUOTE_LENGTH,
                        ),
                    }
                    for entry in item.get(
                        "position_b_evidence",
                        [],
                    )[:1]
                ],
            }
        )

    context = {
        "topic": research_result.get("topic", ""),
        "sources": compact_sources,
        "verified_findings": compact_findings,
        "contradictions": compact_contradictions,
    }

    return context, summary_map


def _validate_evidence_items(
    evidence_items: list[Any],
    summary_map: dict[str, dict[str, Any]],
) -> list[dict[str, str]]:
    """
    Validate evidence against original extracted content.

    Unknown source IDs and invented quotations are rejected.
    """

    valid_evidence = []
    seen = set()

    for item in evidence_items:
        if hasattr(item, "model_dump"):
            item = item.model_dump()

        if not isinstance(item, dict):
            continue

        source_id = item.get("source_id", "")
        quote = item.get("quote", "")

        if not isinstance(source_id, str):
            continue

        if not isinstance(quote, str):
            continue

        source = summary_map.get(source_id)

        if source is None:
            continue

        original_content = source.get(
            "extracted_content",
            "",
        )

        if not _is_exact_evidence(
            quote,
            original_content,
        ):
            continue

        key = (
            source_id,
            _normalize_text(quote),
        )

        if key in seen:
            continue

        seen.add(key)

        valid_evidence.append(
            {
                "source_id": source_id,
                "quote": quote,
            }
        )

    return valid_evidence


def _validate_side_result(
    result: DebateSideResult,
    expected_position: str,
    summary_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if result.position != expected_position:
        raise ValueError(
            f"Expected {expected_position} position, "
            f"received {result.position}."
        )

    valid_arguments = []

    for argument in result.arguments:
        valid_evidence = _validate_evidence_items(
            argument.evidence,
            summary_map,
        )

        # An argument without verified evidence cannot be
        # included as an evidence-supported argument.
        if not valid_evidence:
            continue

        valid_arguments.append(
            {
                **argument.model_dump(exclude={"evidence"}),
                "evidence": valid_evidence,
            }
        )

    if not valid_arguments:
        raise ValueError(
            f"The {expected_position} agent did not produce "
            "any arguments with valid evidence."
        )

    return {
        "position": expected_position,
        "overall_case": result.overall_case,
        "arguments": valid_arguments,
        "strongest_argument": result.strongest_argument,
        "potential_weaknesses": result.potential_weaknesses,
    }


def _validate_rebuttals(
    result: DebateRebuttalResult,
    summary_map: dict[str, dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    validated = {
        "pro_rebuttals": [],
        "con_rebuttals": [],
    }

    for field in validated:
        for rebuttal in getattr(result, field):
            valid_evidence = _validate_evidence_items(
                rebuttal.evidence,
                summary_map,
            )

            if not valid_evidence:
                continue

            validated[field].append(
                {
                    **rebuttal.model_dump(exclude={"evidence"}),
                    "evidence": valid_evidence,
                }
            )

    return validated


def _validate_judge_result(
    result: DebateJudgeResult,
) -> dict[str, Any]:
    """
    Ensure the winner agrees with the returned scores.
    """

    if result.pro_score > result.con_score:
        expected_winner = "pro"

    elif result.con_score > result.pro_score:
        expected_winner = "con"

    else:
        expected_winner = "tie"

    if result.winner != expected_winner:
        raise ValueError(
            "Judge winner does not match the submitted scores."
        )

    return result.model_dump()


def run_debate_agents(
    *,
    topic: str,
    proposition: str,
    focus: str | None,
    research_result: dict[str, Any],
) -> dict[str, Any]:
    """
    Execute the complete four-call debate workflow.

    1. Pro and Con agents execute in parallel.
    2. Rebuttal agent evaluates both sides.
    3. Judge agent produces the final verdict.

    Every generated evidence quotation is validated
    against the original extracted source content.
    """

    context, summary_map = _build_research_context(
        research_result
    )

    if not summary_map:
        raise ValueError(
            "No source summaries are available for debate."
        )

    if not context["verified_findings"] and not context["sources"]:
        raise ValueError(
            "Insufficient research evidence is available."
        )

    research_context = json.dumps(
        context,
        ensure_ascii=False,
    )

    llm = _get_llm()

    pro_chain = (
        PRO_DEBATE_PROMPT
        | llm.with_structured_output(
            DebateSideResult,
            method="json_mode",
        )
    )

    con_chain = (
        CON_DEBATE_PROMPT
        | llm.with_structured_output(
            DebateSideResult,
            method="json_mode",
        )
    )

    common_inputs = {
        "topic": topic,
        "proposition": proposition,
        "focus": focus or "No additional focus.",
        "research_context": research_context,
    }

    # Stage 1: Independent Pro and Con arguments.
    with ThreadPoolExecutor(max_workers=2) as executor:
        pro_future = executor.submit(
            pro_chain.invoke,
            common_inputs,
        )

        con_future = executor.submit(
            con_chain.invoke,
            common_inputs,
        )

        pro_raw = pro_future.result()
        con_raw = con_future.result()

    pro_result = _validate_side_result(
        pro_raw,
        "pro",
        summary_map,
    )

    con_result = _validate_side_result(
        con_raw,
        "con",
        summary_map,
    )

    # Stage 2: Combined rebuttal.
    rebuttal_chain = (
        DEBATE_REBUTTAL_PROMPT
        | llm.with_structured_output(
            DebateRebuttalResult,
            method="json_mode",
        )
    )

    rebuttal_raw = rebuttal_chain.invoke(
        {
            "topic": topic,
            "proposition": proposition,
            "pro_arguments": json.dumps(
                pro_result,
                ensure_ascii=False,
            ),
            "con_arguments": json.dumps(
                con_result,
                ensure_ascii=False,
            ),
            "research_context": research_context,
        }
    )

    rebuttals = _validate_rebuttals(
        rebuttal_raw,
        summary_map,
    )

    # Stage 3: Final judgment.
    judge_chain = (
        DEBATE_JUDGE_PROMPT
        | llm.with_structured_output(
            DebateJudgeResult,
            method="json_mode",
        )
    )

    judge_raw = judge_chain.invoke(
        {
            "topic": topic,
            "proposition": proposition,
            "pro_arguments": json.dumps(
                pro_result,
                ensure_ascii=False,
            ),
            "con_arguments": json.dumps(
                con_result,
                ensure_ascii=False,
            ),
            "rebuttals": json.dumps(
                rebuttals,
                ensure_ascii=False,
            ),
            "research_context": research_context,
        }
    )

    verdict = _validate_judge_result(
        judge_raw
    )

    return {
        "pro": pro_result,
        "con": con_result,
        "rebuttals": rebuttals,
        "verdict": verdict,
        "evidence_validation": {
            "source_count": len(summary_map),
            "validated": True,
        },
    }
