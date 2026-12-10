
from typing import Any, TypedDict


class ResearchState(TypedDict, total=False):
    task_id: str
    project_id: str
    topic: str
    depth: str
    mode: str
    output_language: str
    max_sources: int
    additional_instructions: str | None

    # Custom URL Research
    custom_urls: list[str]
    custom_url_count: int
    failed_custom_url_count: int

    # Persistent project memory context
    project_memory_context: list[dict[str, Any]]
    project_memory_count: int

    # Follow-up research context
    follow_up_context: dict[str, Any]
    is_follow_up: bool

    # Follow-up research comparison
    follow_up_comparison: dict[str, Any]
    follow_up_comparison_completed: bool
    follow_up_comparison_error: str

    research_questions: list[str]
    subtopics: list[str]
    search_queries: list[str]

    sources: list[dict[str, Any]]
    processed_sources: list[dict[str, Any]]
    assessed_sources: list[dict[str, Any]]

    source_summaries: list[dict[str, Any]]
    summarized_source_count: int

    findings: list[dict[str, Any]]
    verified_findings: list[dict[str, Any]]
    contradictions: list[dict[str, Any]]
    common_themes: list[str]
    research_observations: list[str]

    finding_count: int
    contradiction_count: int

    verification_count: int
    verified_finding_count: int
    partially_supported_finding_count: int
    unsupported_finding_count: int
    conflicting_finding_count: int

    # Research Gap Detection
    unanswered_questions: list[dict[str, Any]]
    evidence_gaps: list[dict[str, Any]]
    understudied_areas: list[dict[str, Any]]
    methodological_gaps: list[dict[str, Any]]
    future_research_recommendations: list[dict[str, Any]]

    research_gap_count: int
    unanswered_question_count: int

    # Pros and Cons Analysis
    pros: list[dict[str, Any]]
    cons: list[dict[str, Any]]
    limitations: list[str]
    overall_assessment: str
    assessment_confidence: str
    pros_count: int
    cons_count: int

    # Comparison Engine
    comparison_subjects: list[dict[str, Any]]
    comparison_criteria: list[dict[str, Any]]
    overall_comparison: str
    best_fit_scenarios: list[dict[str, Any]]
    comparison_limitations: list[str]
    comparison_confidence: str
    comparison_subject_count: int
    comparison_criterion_count: int

    # Research Timeline
    timeline_events: list[dict[str, Any]]
    timeline_limitations: list[str]
    timeline_count: int

    # Confidence and Evidence Analysis
    finding_confidence_assessments: list[dict[str, Any]]
    overall_evidence_summary: str
    overall_confidence: str
    evidence_limitations: list[str]
    confidence_assessment_count: int

    # Knowledge Graph
    knowledge_entities: list[dict[str, Any]]
    knowledge_relationships: list[dict[str, Any]]
    knowledge_entity_count: int
    knowledge_relationship_count: int

    # Hypothesis Generation
    hypotheses: list[dict[str, Any]]
    hypothesis_count: int
    overall_hypothesis_assessment: str
    hypothesis_generation_limitations: list[str]

    # Research Gap Recommendations
    research_gap_recommendations: list[dict[str, Any]]
    research_gap_recommendation_count: int
    overall_gap_recommendation_assessment: str
    gap_recommendation_limitations: list[str]

    report: str
    citations: list[dict[str, Any]]

    progress: int
    current_stage: str

    errors: list[str]
    search_errors: list[str]
    source_count: int

    extraction_errors: list[dict[str, Any]]
    extracted_source_count: int
    failed_extraction_count: int

    source_assessment_count: int
    source_categories: list[str]
