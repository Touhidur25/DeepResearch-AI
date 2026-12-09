
from app.services.research_progress_service import (
    build_progress_event_data,
)


def test_build_progress_event_data_returns_complete_snapshot():
    state = {
        "current_stage": "extraction_completed",
        "progress": 40,
        "source_count": 20,
        "extracted_source_count": 15,
        "failed_extraction_count": 5,
        "source_assessment_count": 12,
        "summarized_source_count": 10,
        "verified_finding_count": 8,
        "partially_supported_finding_count": 2,
        "unsupported_finding_count": 1,
        "conflicting_finding_count": 1,
        "contradiction_count": 3,
        "knowledge_entity_count": 14,
        "knowledge_relationship_count": 9,
        "hypothesis_count": 4,
        "research_gap_recommendation_count": 2,
    }

    result = build_progress_event_data(
        state,
        worker_task_id="worker-123",
    )

    assert result["current_stage"] == "extraction_completed"
    assert result["graph_progress"] == 40
    assert result["stage_progress"] == 100
    assert result["worker_task_id"] == "worker-123"

    assert result["source_counts"] == {
        "total": 20,
        "extracted": 15,
        "failed_extraction": 5,
        "assessed": 12,
        "summarized": 10,
    }

    assert result["finding_counts"] == {
        "verified": 8,
        "partially_supported": 2,
        "unsupported": 1,
        "conflicting": 1,
        "contradictions": 3,
    }

    assert result["knowledge_graph_counts"] == {
        "entities": 14,
        "relationships": 9,
    }

    assert result["hypothesis_count"] == 4
    assert result["gap_recommendation_count"] == 2


def test_build_progress_event_data_uses_list_lengths_as_fallback():
    state = {
        "current_stage": "search_completed",
        "progress": 25,
        "sources": [{}, {}, {}],
        "processed_sources": [{}, {}],
        "assessed_sources": [{}],
        "source_summaries": [{}, {}],
        "verified_findings": [{}],
        "contradictions": [{}, {}],
        "knowledge_entities": [{}, {}, {}],
        "knowledge_relationships": [{}],
        "hypotheses": [{}, {}],
        "research_gap_recommendations": [{}],
    }

    result = build_progress_event_data(state)

    assert result["source_counts"]["total"] == 3
    assert result["source_counts"]["extracted"] == 2
    assert result["source_counts"]["assessed"] == 1
    assert result["source_counts"]["summarized"] == 2

    assert result["finding_counts"]["verified"] == 1
    assert result["finding_counts"]["contradictions"] == 2

    assert result["knowledge_graph_counts"]["entities"] == 3
    assert result["knowledge_graph_counts"]["relationships"] == 1

    assert result["hypothesis_count"] == 2
    assert result["gap_recommendation_count"] == 1


def test_build_progress_event_data_handles_empty_state():
    result = build_progress_event_data({})

    assert result["current_stage"] == "unknown"
    assert result["graph_progress"] == 0
    assert result["stage_progress"] == 0

    assert result["source_counts"] == {
        "total": 0,
        "extracted": 0,
        "failed_extraction": 0,
        "assessed": 0,
        "summarized": 0,
    }

    assert result["finding_counts"]["verified"] == 0
    assert result["knowledge_graph_counts"]["entities"] == 0


def test_build_progress_event_data_does_not_accept_boolean_counts():
    state = {
        "current_stage": "planning_completed",
        "progress": True,
        "source_count": True,
        "extracted_source_count": False,
        "sources": [{}, {}],
    }

    result = build_progress_event_data(state)

    assert result["graph_progress"] == 0
    assert result["source_counts"]["total"] == 2
    assert result["source_counts"]["extracted"] == 0


def test_build_progress_event_data_clamps_progress():
    state = {
        "current_stage": "planning_completed",
        "progress": 150,
    }

    result = build_progress_event_data(state)

    assert result["graph_progress"] == 100
    assert result["stage_progress"] == 100


def test_build_progress_event_data_handles_invalid_stage():
    state = {
        "current_stage": "   ",
        "progress": -10,
    }

    result = build_progress_event_data(state)

    assert result["current_stage"] == "unknown"
    assert result["graph_progress"] == 0
    assert result["stage_progress"] == 0
