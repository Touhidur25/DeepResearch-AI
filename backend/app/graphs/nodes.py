
import json

from app.agents.analyzer import generate_research_analysis
from app.agents.assessor import assess_research_sources
from app.agents.comparison_engine import analyze_comparison
from app.agents.evidence_confidence_analyzer import (
    analyze_evidence_confidence,
)
from app.agents.extractor import extract_research_sources
from app.agents.follow_up_comparison import (
    compare_follow_up_research,
)
from app.agents.gap_recommendation_agent import (
    generate_gap_recommendations,
)
from app.agents.hypothesis_generator import (
    generate_research_hypotheses,
)
from app.agents.knowledge_graph_extractor import (
    extract_knowledge_graph,
)
from app.agents.planner import generate_research_plan
from app.agents.pros_cons_analyzer import analyze_pros_and_cons
from app.agents.research_gap_detector import (
    detect_research_gaps_in_sources,
)
from app.agents.searcher import search_research_sources
from app.agents.timeline_generator import (
    generate_research_timeline,
)
from app.agents.verifier import verify_research_findings
from app.graphs.state import ResearchState


def initialize_research(
    state: ResearchState,
) -> dict:
    """Validate research input and initialize workflow state."""

    topic = state.get("topic", "").strip()

    if not topic:
        raise ValueError(
            "Research topic cannot be empty."
        )

    depth = state.get("depth", "beginner")
    mode = state.get("mode", "quick")
    output_language = state.get(
        "output_language",
        "english",
    )
    max_sources = state.get("max_sources", 10)

    if depth not in {
        "beginner",
        "intermediate",
        "advanced",
        "expert",
    }:
        raise ValueError("Invalid research depth.")

    if mode not in {"quick", "deep"}:
        raise ValueError("Invalid research mode.")

    if output_language not in {"english", "bangla"}:
        raise ValueError("Invalid output language.")

    if (
        not isinstance(max_sources, int)
        or isinstance(max_sources, bool)
        or not 1 <= max_sources <= 100
    ):
        raise ValueError(
            "max_sources must be an integer between 1 and 100."
        )

    return {
        "topic": topic,
        "depth": depth,
        "mode": mode,
        "output_language": output_language,
        "max_sources": max_sources,
        "research_questions": [],
        "subtopics": [],
        "search_queries": [],
        "sources": [],
        "processed_sources": [],
        "assessed_sources": [],
        "source_summaries": [],
        "summarized_source_count": 0,
        "findings": [],
        "verified_findings": [],
        "contradictions": [],
        "common_themes": [],
        "research_observations": [],
        "finding_count": 0,
        "contradiction_count": 0,
        "verification_count": 0,
        "verified_finding_count": 0,
        "partially_supported_finding_count": 0,
        "unsupported_finding_count": 0,
        "conflicting_finding_count": 0,

        # Research Gap Detection
        "unanswered_questions": [],
        "evidence_gaps": [],
        "understudied_areas": [],
        "methodological_gaps": [],
        "future_research_recommendations": [],
        "research_gap_count": 0,
        "unanswered_question_count": 0,

        # Pros and Cons Analysis
        "pros": [],
        "cons": [],
        "limitations": [],
        "overall_assessment": "",
        "assessment_confidence": "insufficient",
        "pros_count": 0,
        "cons_count": 0,

        # Comparison Engine
        "comparison_subjects": [],
        "comparison_criteria": [],
        "overall_comparison": "",
        "best_fit_scenarios": [],
        "comparison_limitations": [],
        "comparison_confidence": "insufficient",
        "comparison_subject_count": 0,
        "comparison_criterion_count": 0,

        # Research Timeline
        "timeline_events": [],
        "timeline_limitations": [],
        "timeline_count": 0,

        # Confidence and Evidence Analysis
        "finding_confidence_assessments": [],
        "overall_evidence_summary": "",
        "overall_confidence": "insufficient",
        "evidence_limitations": [],
        "confidence_assessment_count": 0,

        # Knowledge Graph
        "knowledge_entities": [],
        "knowledge_relationships": [],
        "knowledge_entity_count": 0,
        "knowledge_relationship_count": 0,

        # Hypothesis Generation
        "hypotheses": [],
        "hypothesis_count": 0,
        "overall_hypothesis_assessment": "",
        "hypothesis_generation_limitations": [],

        # Research Gap Recommendations
        "research_gap_recommendations": [],
        "research_gap_recommendation_count": 0,
        "overall_gap_recommendation_assessment": "",
        "gap_recommendation_limitations": [],

        # Follow-up research comparison
        "follow_up_comparison": {},
        "follow_up_comparison_completed": False,
        "follow_up_comparison_error": "",

        "report": "",
        "citations": [],
        "progress": 0,
        "current_stage": "initialized",
        "errors": [],
        "search_errors": [],
        "source_count": 0,
        "extraction_errors": [],
        "extracted_source_count": 0,
        "failed_extraction_count": 0,
        "source_assessment_count": 0,
        "source_categories": [],
    }


def plan_research(
    state: ResearchState,
) -> dict:
    research_plan = generate_research_plan(state)

    return {
        **research_plan,
        "progress": 10,
        "current_stage": "planning_completed",
    }


def search_web_sources(
    state: ResearchState,
) -> dict:
    # Academic search is enabled only for actual graph execution.
    search_state = {
        **state,
        "include_academic_papers": True,
    }

    search_result = search_research_sources(search_state)

    return {
        "sources": search_result["sources"],
        "search_errors": search_result["search_errors"],
        "source_count": search_result["source_count"],
        "academic_paper_count": search_result.get(
            "academic_paper_count",
            0,
        ),
        "academic_search_errors": search_result.get(
            "academic_search_errors",
            {},
        ),
        "progress": 25,
        "current_stage": "search_completed",
    }


def extract_web_sources(
    state: ResearchState,
) -> dict:
    extraction_result = extract_research_sources(state)

    return {
        **extraction_result,
        "progress": 40,
        "current_stage": "extraction_completed",
    }


def classify_and_assess_sources(
    state: ResearchState,
) -> dict:
    assessment_result = assess_research_sources(state)

    return {
        **assessment_result,
        "progress": 50,
        "current_stage": "source_assessment_completed",
    }


def analyze_research_sources(
    state: ResearchState,
) -> dict:
    return generate_research_analysis(state)


def verify_research_facts(
    state: ResearchState,
) -> dict:
    return verify_research_findings(state)


def detect_research_gaps(
    state: ResearchState,
) -> dict:
    """Detect unanswered questions and potential research gaps."""

    return detect_research_gaps_in_sources(state)


def analyze_research_pros_and_cons(
    state: ResearchState,
) -> dict:
    """Analyze research advantages and disadvantages."""

    return analyze_pros_and_cons(state)


def analyze_research_comparison(
    state: ResearchState,
) -> dict:
    """Compare research-supported subjects using source evidence."""

    comparison_result = analyze_comparison(state)

    return {
        "comparison_subjects": comparison_result["subjects"],
        "comparison_criteria": comparison_result["criteria"],
        "overall_comparison": comparison_result["overall_comparison"],
        "best_fit_scenarios": comparison_result["best_fit_scenarios"],
        "comparison_limitations": comparison_result["limitations"],
        "comparison_confidence": comparison_result[
            "comparison_confidence"
        ],
        "comparison_subject_count": comparison_result["subject_count"],
        "comparison_criterion_count": comparison_result[
            "criterion_count"
        ],
        "progress": comparison_result["progress"],
        "current_stage": comparison_result["current_stage"],
    }


def generate_research_timeline_node(
    state: ResearchState,
) -> dict:
    """Generate a chronological timeline from validated source evidence."""

    timeline_result = generate_research_timeline(state)

    return {
        "timeline_events": timeline_result["timeline_events"],
        "timeline_limitations": timeline_result[
            "timeline_limitations"
        ],
        "timeline_count": timeline_result["timeline_count"],
        "progress": 97,
        "current_stage": timeline_result["current_stage"],
    }


def analyze_research_evidence_confidence(
    state: ResearchState,
) -> dict:
    """Evaluate finding-level evidence strength and calibrated confidence."""

    confidence_result = analyze_evidence_confidence(state)

    return {
        "finding_confidence_assessments": confidence_result[
            "finding_confidence_assessments"
        ],
        "overall_evidence_summary": confidence_result[
            "overall_evidence_summary"
        ],
        "overall_confidence": confidence_result[
            "overall_confidence"
        ],
        "evidence_limitations": confidence_result[
            "evidence_limitations"
        ],
        "confidence_assessment_count": confidence_result[
            "confidence_assessment_count"
        ],
        "progress": 100,
        "current_stage": confidence_result["current_stage"],
    }


def extract_research_knowledge_graph(
    state: ResearchState,
) -> dict:
    """Extract validated entities and relationships from research sources."""

    knowledge_graph_result = extract_knowledge_graph(state)

    return {
        "knowledge_entities": knowledge_graph_result[
            "knowledge_entities"
        ],
        "knowledge_relationships": knowledge_graph_result[
            "knowledge_relationships"
        ],
        "knowledge_entity_count": knowledge_graph_result[
            "knowledge_entity_count"
        ],
        "knowledge_relationship_count": knowledge_graph_result[
            "knowledge_relationship_count"
        ],
        "progress": 100,
        "current_stage": "knowledge_graph_extraction_completed",
    }


def generate_research_hypotheses_node(
    state: ResearchState,
) -> dict:
    """Generate evidence-grounded research hypotheses."""

    hypothesis_result = generate_research_hypotheses(state)

    return {
        "hypotheses": hypothesis_result["hypotheses"],
        "hypothesis_count": hypothesis_result["hypothesis_count"],
        "overall_hypothesis_assessment": hypothesis_result[
            "overall_hypothesis_assessment"
        ],
        "hypothesis_generation_limitations": hypothesis_result[
            "hypothesis_generation_limitations"
        ],
        "progress": 100,
        "current_stage": hypothesis_result["current_stage"],
    }


def generate_research_gap_recommendations_node(
    state: ResearchState,
) -> dict:
    """Generate prioritized recommendations from validated research gaps."""

    research_gap_analysis = {
        "unanswered_questions": state.get(
            "unanswered_questions",
            [],
        ),
        "evidence_gaps": state.get(
            "evidence_gaps",
            [],
        ),
        "understudied_areas": state.get(
            "understudied_areas",
            [],
        ),
        "methodological_gaps": state.get(
            "methodological_gaps",
            [],
        ),
    }

    source_context = json.dumps(
        {
            "source_summaries": state.get(
                "source_summaries",
                [],
            )[:12],
            "verified_findings": state.get(
                "verified_findings",
                [],
            )[:12],
        },
        ensure_ascii=False,
        default=str,
    )[:10000]

    recommendation_result = generate_gap_recommendations(
        research_topic=state.get("topic", ""),
        research_gap_analysis=research_gap_analysis,
        hypotheses=state.get("hypotheses", []),
        source_context=source_context,
    )

    return {
        "research_gap_recommendations": recommendation_result[
            "research_gap_recommendations"
        ],
        "research_gap_recommendation_count": recommendation_result[
            "research_gap_recommendation_count"
        ],
        "overall_gap_recommendation_assessment": recommendation_result[
            "overall_gap_recommendation_assessment"
        ],
        "gap_recommendation_limitations": recommendation_result[
            "gap_recommendation_limitations"
        ],
        "progress": 100,
        "current_stage": "gap_recommendations_completed",
    }


def compare_follow_up_research_node(
    state: ResearchState,
) -> dict:
    """Compare current follow-up findings with original research."""

    if not state.get("is_follow_up", False):
        return {
            "follow_up_comparison": {},
            "follow_up_comparison_completed": False,
            "follow_up_comparison_error": "",
        }

    comparison_result = compare_follow_up_research(state)

    return {
        **comparison_result,
        "progress": 100,
        "current_stage": "follow_up_comparison_completed",
    }
