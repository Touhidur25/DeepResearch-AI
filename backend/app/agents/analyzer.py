
import re
from difflib import SequenceMatcher
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.source_analysis import (
    CROSS_SOURCE_ANALYSIS_PROMPT,
    GLOBAL_CONTRADICTION_PROMPT,
    SOURCE_SUMMARY_PROMPT,
)
from app.schemas.source_analysis import (
    ContradictionAnalysis,
    CrossSourceAnalysis,
    SourceSummary,
)


MAX_SUMMARY_CONTENT = 1400
ANALYSIS_BATCH_SIZE = 4
FINDING_SIMILARITY_THRESHOLD = 0.82

MAX_ANALYSIS_SUMMARY_LENGTH = 650
MAX_ANALYSIS_ITEMS = 3
MAX_ANALYSIS_ITEM_LENGTH = 180
MAX_ANALYSIS_QUOTE_LENGTH = 220

MAX_GLOBAL_SUMMARY_LENGTH = 400
MAX_GLOBAL_ITEMS = 2
MAX_GLOBAL_ITEM_LENGTH = 140
MAX_GLOBAL_QUOTE_LENGTH = 180

CONTRADICTION_CLASSIFICATIONS = (
    "direct_contradiction",
    "contextual_difference",
    "insufficient_evidence",
)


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
    """
    Normalize whitespace and casing for evidence comparison.
    """

    return re.sub(
        r"\s+",
        " ",
        value,
    ).strip().casefold()


def _compact_text(
    value: str,
    max_length: int,
) -> str:
    """
    Reduce text length before sending it to the LLM.
    """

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


def _compact_items(
    items: list[str],
    max_items: int = MAX_ANALYSIS_ITEMS,
    max_length: int = MAX_ANALYSIS_ITEM_LENGTH,
) -> list[str]:
    """
    Compact a list of text items for analysis.
    """

    return [
        compacted
        for item in items[:max_items]
        if isinstance(item, str)
        and (
            compacted := _compact_text(
                item,
                max_length,
            )
        )
    ]


def _is_exact_evidence(
    quote: str,
    source_content: str,
) -> bool:
    """
    Check whether a quotation exists in source content.
    Whitespace differences are ignored.
    """

    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(source_content)

    if len(normalized_quote) < 10:
        return False

    return normalized_quote in normalized_content


def _validate_source_ids(
    source_ids: list[str],
    valid_ids: set[str],
) -> None:
    if not source_ids:
        raise ValueError(
            "Analysis returned an empty source reference."
        )

    invalid_ids = set(source_ids) - valid_ids

    if invalid_ids:
        raise ValueError(
            "Analysis returned unknown source IDs: "
            f"{sorted(invalid_ids)}"
        )


def _calibrate_confidence(
    source_ids: list[str],
) -> str:
    """
    Calibrate confidence using distinct supporting sources.

    This is a simple evidence-count heuristic, not a
    complete statistical confidence calculation.
    """

    count = len(set(source_ids))

    if count >= 3:
        return "high"

    if count == 2:
        return "medium"

    return "low"


def _validate_finding_evidence(
    finding: dict[str, Any],
    summary_map: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """
    Validate finding quotations against original content.
    """

    valid_evidence = []
    valid_source_ids = set()

    for evidence in finding.get("evidence", []):
        source_id = evidence.get("source_id", "")
        quote = evidence.get("quote", "")

        source = summary_map.get(source_id)

        if not source or not quote:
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

        valid_evidence.append(
            {
                "source_id": source_id,
                "quote": quote,
            }
        )

        valid_source_ids.add(source_id)

    if not valid_evidence:
        return None

    declared_ids = set(
        finding.get("supporting_source_ids", [])
    )

    if not valid_source_ids.issubset(declared_ids):
        return None

    finding["evidence"] = valid_evidence

    finding["supporting_source_ids"] = sorted(
        valid_source_ids
    )

    finding["confidence"] = _calibrate_confidence(
        finding["supporting_source_ids"]
    )

    return finding


def _validate_contradiction_evidence(
    contradiction: dict[str, Any],
    summary_map: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """
    Validate both positions independently.

    Every declared source must have a corresponding exact
    evidence quotation from its original extracted content.
    """

    classification = contradiction.get(
        "classification"
    )

    if classification not in CONTRADICTION_CLASSIFICATIONS:
        return None

    classification_reason = contradiction.get(
        "classification_reason",
        "",
    )

    if not isinstance(classification_reason, str):
        return None

    if not classification_reason.strip():
        return None

    positions = [
        (
            "position_a_source_ids",
            "position_a_evidence",
        ),
        (
            "position_b_source_ids",
            "position_b_evidence",
        ),
    ]

    validated_positions = []

    for source_ids_key, evidence_key in positions:
        declared_ids = set(
            contradiction.get(source_ids_key, [])
        )

        if not declared_ids:
            return None

        valid_evidence = []
        valid_source_ids = set()

        for evidence in contradiction.get(evidence_key, []):
            source_id = evidence.get("source_id", "")
            quote = evidence.get("quote", "")

            if source_id not in declared_ids:
                continue

            source = summary_map.get(source_id)

            if not source or not quote:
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

            valid_evidence.append(
                {
                    "source_id": source_id,
                    "quote": quote,
                }
            )

            valid_source_ids.add(source_id)

        # Every declared source must have valid evidence.
        if valid_source_ids != declared_ids:
            return None

        validated_positions.append(
            (
                sorted(valid_source_ids),
                valid_evidence,
            )
        )

    contradiction["position_a_source_ids"] = (
        validated_positions[0][0]
    )

    contradiction["position_a_evidence"] = (
        validated_positions[0][1]
    )

    contradiction["position_b_source_ids"] = (
        validated_positions[1][0]
    )

    contradiction["position_b_evidence"] = (
        validated_positions[1][1]
    )

    contradiction["classification_reason"] = (
        classification_reason.strip()
    )

    return contradiction


def _merge_duplicate_findings(
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Merge identical or highly similar findings globally.
    """

    merged: list[dict[str, Any]] = []

    for finding in findings:
        normalized_finding = _normalize_text(
            finding["finding"]
        )

        duplicate = None

        for existing in merged:
            existing_normalized = _normalize_text(
                existing["finding"]
            )

            similarity = SequenceMatcher(
                None,
                normalized_finding,
                existing_normalized,
            ).ratio()

            if similarity >= FINDING_SIMILARITY_THRESHOLD:
                duplicate = existing
                break

        if duplicate is None:
            merged.append(
                {
                    **finding,
                    "supporting_source_ids": list(
                        finding["supporting_source_ids"]
                    ),
                    "evidence": list(
                        finding["evidence"]
                    ),
                }
            )
            continue

        duplicate_ids = set(
            duplicate["supporting_source_ids"]
        )

        duplicate_ids.update(
            finding["supporting_source_ids"]
        )

        duplicate["supporting_source_ids"] = sorted(
            duplicate_ids
        )

        evidence_map = {
            (
                item["source_id"],
                _normalize_text(item["quote"]),
            ): item
            for item in duplicate["evidence"]
        }

        for item in finding["evidence"]:
            key = (
                item["source_id"],
                _normalize_text(item["quote"]),
            )

            evidence_map[key] = item

        duplicate["evidence"] = list(
            evidence_map.values()
        )

        duplicate["confidence"] = _calibrate_confidence(
            duplicate["supporting_source_ids"]
        )

        if (
            len(finding.get("explanation", ""))
            > len(duplicate.get("explanation", ""))
        ):
            duplicate["explanation"] = finding[
                "explanation"
            ]

    return merged


def _build_analysis_summaries(
    batch: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Build compact summaries for normal cross-source analysis.
    """

    return [
        {
            "source_id": item["source_id"],
            "title": _compact_text(
                item["title"],
                150,
            ),
            "summary": _compact_text(
                item["summary"],
                MAX_ANALYSIS_SUMMARY_LENGTH,
            ),
            "key_points": _compact_items(
                item["key_points"],
            ),
            "important_claims": _compact_items(
                item["important_claims"],
            ),
            "evidence_quotes": [
                _compact_text(
                    quote,
                    MAX_ANALYSIS_QUOTE_LENGTH,
                )
                for quote in item["evidence_quotes"][:3]
            ],
        }
        for item in batch
    ]


def _build_global_summaries(
    summaries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Build compact summaries for global contradiction detection.

    All sources are included, regardless of their original
    analysis batch.
    """

    return [
        {
            "source_id": item["source_id"],
            "title": _compact_text(
                item["title"],
                120,
            ),
            "summary": _compact_text(
                item["summary"],
                MAX_GLOBAL_SUMMARY_LENGTH,
            ),
            "important_claims": _compact_items(
                item["important_claims"],
                max_items=MAX_GLOBAL_ITEMS,
                max_length=MAX_GLOBAL_ITEM_LENGTH,
            ),
            "key_points": _compact_items(
                item["key_points"],
                max_items=MAX_GLOBAL_ITEMS,
                max_length=MAX_GLOBAL_ITEM_LENGTH,
            ),
            "evidence_quotes": [
                _compact_text(
                    quote,
                    MAX_GLOBAL_QUOTE_LENGTH,
                )
                for quote in item["evidence_quotes"][:2]
            ],
        }
        for item in summaries
    ]


def summarize_research_sources(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Generate one summary per source.
    """

    sources = state.get("assessed_sources") or []

    if not sources:
        raise ValueError(
            "No assessed sources are available."
        )

    llm = _get_llm()

    summary_chain = (
        SOURCE_SUMMARY_PROMPT
        | llm.with_structured_output(
            SourceSummary,
            method="json_mode",
        )
    )

    summaries = []

    for source in sources:
        source_id = source["source_id"]

        if source.get("extraction_status") != "success":
            continue

        content = source.get(
            "extracted_content",
            "",
        )

        if not content.strip():
            continue

        result = summary_chain.invoke(
            {
                "topic": state.get("topic", ""),
                "source": {
                    "source_id": source_id,
                    "title": source.get("title", ""),
                    "url": source.get("url", ""),
                    "category": source.get(
                        "source_category",
                        "unknown",
                    ),
                },
                "content": content[:MAX_SUMMARY_CONTENT],
            }
        )

        if result.source_id != source_id:
            raise ValueError(
                "Source summary ID mismatch. "
                f"Expected {source_id}, "
                f"received {result.source_id}."
            )

        valid_quotes = [
            quote
            for quote in result.evidence_quotes
            if _is_exact_evidence(
                quote,
                content,
            )
        ]

        if not valid_quotes:
            continue

        summaries.append(
            {
                **result.model_dump(),
                "evidence_quotes": valid_quotes,
                "title": source.get("title", ""),
                "url": source.get("url", ""),
                "credibility_score": source.get(
                    "credibility_score",
                ),
                "source_category": source.get(
                    "source_category",
                    "unknown",
                ),
                "extracted_content": content,
            }
        )

    if not summaries:
        raise ValueError(
            "No source summaries with valid evidence "
            "could be generated."
        )

    return {
        "source_summaries": summaries,
        "summarized_source_count": len(summaries),
    }


def analyze_source_batches(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Analyze source summaries in batches for findings,
    then detect and classify disagreements globally.
    """

    summaries = state.get("source_summaries") or []

    if not summaries:
        raise ValueError(
            "No source summaries are available."
        )

    llm = _get_llm()

    analysis_chain = (
        CROSS_SOURCE_ANALYSIS_PROMPT
        | llm.with_structured_output(
            CrossSourceAnalysis,
            method="json_mode",
        )
    )

    contradiction_chain = (
        GLOBAL_CONTRADICTION_PROMPT
        | llm.with_structured_output(
            ContradictionAnalysis,
            method="json_mode",
        )
    )

    summary_map = {
        item["source_id"]: item
        for item in summaries
    }

    all_findings = []
    all_common_themes = []

    # Stage 1: Findings and common themes.
    for start in range(
        0,
        len(summaries),
        ANALYSIS_BATCH_SIZE,
    ):
        batch = summaries[
            start:start + ANALYSIS_BATCH_SIZE
        ]

        batch_ids = {
            item["source_id"]
            for item in batch
        }

        compact_summaries = _build_analysis_summaries(
            batch
        )

        result = analysis_chain.invoke(
            {
                "topic": state.get("topic", ""),
                "research_questions": (
                    state.get("research_questions", [])
                )[:3],
                "source_summaries": compact_summaries,
            }
        )

        for raw_finding in result.findings:
            finding = raw_finding.model_dump()

            _validate_source_ids(
                finding["supporting_source_ids"],
                batch_ids,
            )

            validated = _validate_finding_evidence(
                finding,
                summary_map,
            )

            if validated:
                all_findings.append(validated)

        all_common_themes.extend(
            result.common_themes
        )

    # Stage 2: Global contradiction detection.
    # All sources are compared, regardless of their batch.
    global_summaries = _build_global_summaries(
        summaries
    )

    contradiction_result = contradiction_chain.invoke(
        {
            "topic": state.get("topic", ""),
            "research_questions": (
                state.get("research_questions", [])
            )[:3],
            "source_summaries": global_summaries,
        }
    )

    global_contradictions = []

    all_source_ids = set(summary_map)

    for raw_contradiction in (
        contradiction_result.contradictions
    ):
        contradiction = raw_contradiction.model_dump()

        _validate_source_ids(
            contradiction["position_a_source_ids"],
            all_source_ids,
        )

        _validate_source_ids(
            contradiction["position_b_source_ids"],
            all_source_ids,
        )

        validated = _validate_contradiction_evidence(
            contradiction,
            summary_map,
        )

        if validated:
            global_contradictions.append(validated)

    # Stage 3: Consolidate findings.
    global_findings = _merge_duplicate_findings(
        all_findings
    )

    common_themes = list(
        dict.fromkeys(
            theme.strip()
            for theme in all_common_themes
            if isinstance(theme, str) and theme.strip()
        )
    )

    # Stage 4: Count contradiction classifications.
    classification_counts = {
        classification: 0
        for classification in CONTRADICTION_CLASSIFICATIONS
    }

    for contradiction in global_contradictions:
        classification = contradiction["classification"]

        classification_counts[classification] += 1

    research_observations = [
        (
            f"{finding['finding']} "
            f"(supported by "
            f"{len(finding['supporting_source_ids'])} "
            f"source(s); confidence: "
            f"{finding['confidence']})"
        )
        for finding in global_findings
    ]

    return {
        "findings": global_findings,
        "contradictions": global_contradictions,
        "common_themes": common_themes,
        "research_observations": research_observations,
        "finding_count": len(global_findings),
        "contradiction_count": len(global_contradictions),
        "contradiction_classification_counts": (
            classification_counts
        ),
        "progress": 65,
        "current_stage": "cross_source_analysis_completed",
    }


def generate_research_analysis(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Run source summarization followed by cross-source analysis.
    """

    summary_result = summarize_research_sources(
        state
    )

    updated_state = {
        **state,
        **summary_result,
    }

    analysis_result = analyze_source_batches(
        updated_state
    )

    return {
        **summary_result,
        **analysis_result,
    }
