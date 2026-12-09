
from langgraph.graph import END, START, StateGraph

from app.graphs.nodes import (
    analyze_research_comparison,
    analyze_research_evidence_confidence,
    analyze_research_pros_and_cons,
    analyze_research_sources,
    classify_and_assess_sources,
    compare_follow_up_research_node,
    detect_research_gaps,
    extract_research_knowledge_graph,
    extract_web_sources,
    generate_research_gap_recommendations_node,
    generate_research_hypotheses_node,
    generate_research_timeline_node,
    initialize_research,
    plan_research,
    search_web_sources,
    verify_research_facts,
)
from app.graphs.state import ResearchState


def build_research_graph():
    """Build the main research workflow graph."""

    graph = StateGraph(ResearchState)

    graph.add_node(
        "initialize_research",
        initialize_research,
    )

    graph.add_node(
        "plan_research",
        plan_research,
    )

    graph.add_node(
        "search_web_sources",
        search_web_sources,
    )

    graph.add_node(
        "extract_web_sources",
        extract_web_sources,
    )

    graph.add_node(
        "classify_and_assess_sources",
        classify_and_assess_sources,
    )

    graph.add_node(
        "analyze_research_sources",
        analyze_research_sources,
    )

    graph.add_node(
        "verify_research_facts",
        verify_research_facts,
    )

    graph.add_node(
        "detect_research_gaps",
        detect_research_gaps,
    )

    graph.add_node(
        "analyze_research_pros_and_cons",
        analyze_research_pros_and_cons,
    )

    graph.add_node(
        "analyze_research_comparison",
        analyze_research_comparison,
    )

    graph.add_node(
        "generate_research_timeline",
        generate_research_timeline_node,
    )

    graph.add_node(
        "analyze_research_evidence_confidence",
        analyze_research_evidence_confidence,
    )

    graph.add_node(
        "extract_research_knowledge_graph",
        extract_research_knowledge_graph,
    )

    graph.add_node(
        "generate_research_hypotheses",
        generate_research_hypotheses_node,
    )

    graph.add_node(
        "generate_research_gap_recommendations",
        generate_research_gap_recommendations_node,
    )

    graph.add_node(
        "compare_follow_up_research",
        compare_follow_up_research_node,
    )

    graph.add_edge(
        START,
        "initialize_research",
    )

    graph.add_edge(
        "initialize_research",
        "plan_research",
    )

    graph.add_edge(
        "plan_research",
        "search_web_sources",
    )

    graph.add_edge(
        "search_web_sources",
        "extract_web_sources",
    )

    graph.add_edge(
        "extract_web_sources",
        "classify_and_assess_sources",
    )

    graph.add_edge(
        "classify_and_assess_sources",
        "analyze_research_sources",
    )

    graph.add_edge(
        "analyze_research_sources",
        "verify_research_facts",
    )

    graph.add_edge(
        "verify_research_facts",
        "detect_research_gaps",
    )

    graph.add_edge(
        "detect_research_gaps",
        "analyze_research_pros_and_cons",
    )

    graph.add_edge(
        "analyze_research_pros_and_cons",
        "analyze_research_comparison",
    )

    graph.add_edge(
        "analyze_research_comparison",
        "generate_research_timeline",
    )

    graph.add_edge(
        "generate_research_timeline",
        "analyze_research_evidence_confidence",
    )

    graph.add_edge(
        "analyze_research_evidence_confidence",
        "extract_research_knowledge_graph",
    )

    graph.add_edge(
        "extract_research_knowledge_graph",
        "generate_research_hypotheses",
    )

    graph.add_edge(
        "generate_research_hypotheses",
        "generate_research_gap_recommendations",
    )

    graph.add_edge(
        "generate_research_gap_recommendations",
        "compare_follow_up_research",
    )

    graph.add_edge(
        "compare_follow_up_research",
        END,
    )

    return graph.compile()


research_graph = build_research_graph()
