
from app.graphs.research_graph import build_research_graph


EXPECTED_NODES = [
    "initialize_research",
    "plan_research",
    "search_web_sources",
    "extract_web_sources",
    "classify_and_assess_sources",
    "analyze_research_sources",
    "verify_research_facts",
    "detect_research_gaps",
    "analyze_research_pros_and_cons",
    "analyze_research_comparison",
    "generate_research_timeline",
    "analyze_research_evidence_confidence",
    "extract_research_knowledge_graph",
    "generate_research_hypotheses",
    "generate_research_gap_recommendations",
    "compare_follow_up_research",
]


EXPECTED_EDGES = [
    ("__start__", "initialize_research"),
    ("initialize_research", "plan_research"),
    ("plan_research", "search_web_sources"),
    ("search_web_sources", "extract_web_sources"),
    ("extract_web_sources", "classify_and_assess_sources"),
    ("classify_and_assess_sources", "analyze_research_sources"),
    ("analyze_research_sources", "verify_research_facts"),
    ("verify_research_facts", "detect_research_gaps"),
    ("detect_research_gaps", "analyze_research_pros_and_cons"),
    ("analyze_research_pros_and_cons", "analyze_research_comparison"),
    ("analyze_research_comparison", "generate_research_timeline"),
    ("generate_research_timeline", "analyze_research_evidence_confidence"),
    ("analyze_research_evidence_confidence", "extract_research_knowledge_graph"),
    ("extract_research_knowledge_graph", "generate_research_hypotheses"),
    ("generate_research_hypotheses", "generate_research_gap_recommendations"),
    ("generate_research_gap_recommendations", "compare_follow_up_research"),
    ("compare_follow_up_research", "__end__"),
]


def test_research_graph_contains_all_original_nodes():
    graph = build_research_graph()
    graph_nodes = graph.get_graph().nodes

    for node_name in EXPECTED_NODES:
        assert node_name in graph_nodes

    actual_research_nodes = [
        node_name
        for node_name in graph_nodes
        if node_name not in {"__start__", "__end__"}
    ]

    assert len(actual_research_nodes) == 16


def test_research_graph_preserves_original_execution_order():
    graph = build_research_graph()
    graph_edges = graph.get_graph().edges

    actual_edges = {
        (edge.source, edge.target)
        for edge in graph_edges
    }

    expected_edges = set(EXPECTED_EDGES)

    assert actual_edges == expected_edges
