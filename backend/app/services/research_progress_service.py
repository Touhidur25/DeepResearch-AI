
from typing import Any


def _safe_count(
    state: dict[str, Any],
    count_key: str,
    list_key: str | None = None,
) -> int:
    """Return a valid non-negative count from graph state."""

    value = state.get(count_key)

    if isinstance(value, int) and not isinstance(value, bool):
        return max(value, 0)

    if list_key:
        records = state.get(list_key)

        if isinstance(records, list):
            return len(records)

    return 0


def build_progress_event_data(
    state: dict[str, Any],
    worker_task_id: str | None = None,
) -> dict[str, Any]:
    """
    Build a structured live-progress snapshot from the latest graph state.

    All counters are taken from existing graph state fields.
    No source or finding counts are inferred from unrelated values.
    """

    current_stage = state.get("current_stage")

    if not isinstance(current_stage, str) or not current_stage.strip():
        current_stage = "unknown"

    current_stage = current_stage.strip()

    graph_progress = state.get("progress", 0)

    if (
        not isinstance(graph_progress, int)
        or isinstance(graph_progress, bool)
    ):
        graph_progress = 0

    graph_progress = min(max(graph_progress, 0), 100)

    stage_progress = (
        100
        if current_stage.endswith("_completed")
        else 0
    )

    total_sources = _safe_count(
        state,
        "source_count",
        "sources",
    )

    extracted_sources = _safe_count(
        state,
        "extracted_source_count",
        "processed_sources",
    )

    failed_extractions = _safe_count(
        state,
        "failed_extraction_count",
        "extraction_errors",
    )

    assessed_sources = _safe_count(
        state,
        "source_assessment_count",
        "assessed_sources",
    )

    summarized_sources = _safe_count(
        state,
        "summarized_source_count",
        "source_summaries",
    )

    verified_findings = _safe_count(
        state,
        "verified_finding_count",
        "verified_findings",
    )

    partially_supported_findings = _safe_count(
        state,
        "partially_supported_finding_count",
    )

    unsupported_findings = _safe_count(
        state,
        "unsupported_finding_count",
    )

    conflicting_findings = _safe_count(
        state,
        "conflicting_finding_count",
    )

    contradictions = _safe_count(
        state,
        "contradiction_count",
        "contradictions",
    )

    knowledge_entities = _safe_count(
        state,
        "knowledge_entity_count",
        "knowledge_entities",
    )

    knowledge_relationships = _safe_count(
        state,
        "knowledge_relationship_count",
        "knowledge_relationships",
    )

    hypotheses = _safe_count(
        state,
        "hypothesis_count",
        "hypotheses",
    )

    gap_recommendations = _safe_count(
        state,
        "research_gap_recommendation_count",
        "research_gap_recommendations",
    )

    data: dict[str, Any] = {
        "current_stage": current_stage,
        "graph_progress": graph_progress,
        "stage_progress": stage_progress,
        "source_counts": {
            "total": total_sources,
            "extracted": extracted_sources,
            "failed_extraction": failed_extractions,
            "assessed": assessed_sources,
            "summarized": summarized_sources,
        },
        "finding_counts": {
            "verified": verified_findings,
            "partially_supported": partially_supported_findings,
            "unsupported": unsupported_findings,
            "conflicting": conflicting_findings,
            "contradictions": contradictions,
        },
        "knowledge_graph_counts": {
            "entities": knowledge_entities,
            "relationships": knowledge_relationships,
        },
        "hypothesis_count": hypotheses,
        "gap_recommendation_count": gap_recommendations,
    }

    if worker_task_id:
        data["worker_task_id"] = worker_task_id

    return data
