
import logging
import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

from app.services.research_agent_monitoring_service import (
    ResearchAgentMonitoringService,
)


logger = logging.getLogger(__name__)

_MONITOR = ResearchAgentMonitoringService()


AGENT_METADATA: dict[str, tuple[str, str, str]] = {
    "initialize_research": (
        "Research Initialization",
        "workflow",
        "Initialize research task",
    ),
    "plan_research": (
        "Research Planner",
        "agent",
        "Create research plan",
    ),
    "search_web_sources": (
        "Web Search",
        "tool",
        "Search for relevant web sources",
    ),
    "extract_web_sources": (
        "Source Extraction",
        "agent",
        "Extract information from sources",
    ),
    "classify_and_assess_sources": (
        "Source Assessment",
        "agent",
        "Classify and assess source credibility",
    ),
    "analyze_research_sources": (
        "Research Analysis",
        "agent",
        "Analyze collected research sources",
    ),
    "verify_research_facts": (
        "Fact Verification",
        "agent",
        "Verify research claims against evidence",
    ),
    "detect_research_gaps": (
        "Research Gap Detector",
        "agent",
        "Identify research gaps",
    ),
    "analyze_research_pros_and_cons": (
        "Pros and Cons Analysis",
        "agent",
        "Analyze advantages and disadvantages",
    ),
    "analyze_research_comparison": (
        "Comparison Analysis",
        "agent",
        "Compare research subjects",
    ),
    "generate_research_timeline": (
        "Timeline Generator",
        "agent",
        "Generate research timeline",
    ),
    "analyze_research_evidence_confidence": (
        "Evidence Confidence Analysis",
        "agent",
        "Assess evidence and confidence",
    ),
    "extract_research_knowledge_graph": (
        "Knowledge Graph Extraction",
        "agent",
        "Extract entities and relationships",
    ),
    "generate_research_hypotheses": (
        "Hypothesis Generator",
        "agent",
        "Generate evidence-based hypotheses",
    ),
    "generate_research_gap_recommendations": (
        "Gap Recommendations",
        "agent",
        "Generate actionable research recommendations",
    ),
    "compare_follow_up_research": (
        "Follow-up Research Comparison",
        "agent",
        "Compare follow-up findings with parent research",
    ),
}


def _get_task_id(state: dict[str, Any]) -> UUID | None:
    raw_task_id = state.get("task_id")

    if raw_task_id is None:
        return None

    try:
        if isinstance(raw_task_id, UUID):
            return raw_task_id
        return UUID(str(raw_task_id))
    except (TypeError, ValueError, AttributeError):
        logger.warning("Invalid task_id in graph state: %r", raw_task_id)
        return None


def instrument_research_node(
    node_name: str,
    node_function: Callable[[dict[str, Any]], dict[str, Any]],
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    agent_role, execution_type, activity = AGENT_METADATA.get(
        node_name,
        (
            node_name.replace("_", " ").title(),
            "agent",
            "Execute research stage",
        ),
    )

    def monitored_node(state: dict[str, Any]) -> dict[str, Any]:
        task_id = _get_task_id(state)

        if task_id is None:
            return node_function(state)

        started_at = time.perf_counter()

        run_id = _MONITOR.start_run(
            task_id=task_id,
            agent_name=node_name,
            agent_role=agent_role,
            execution_type=execution_type,
            current_activity=activity,
            input_state=state,
        )

        try:
            output = node_function(state)

        except Exception as exc:
            duration_ms = int(
                (time.perf_counter() - started_at) * 1000
            )

            _MONITOR.fail_run(
                run_id=run_id,
                task_id=task_id,
                agent_name=node_name,
                agent_role=agent_role,
                error=exc,
                duration_ms=duration_ms,
            )
            raise

        duration_ms = int(
            (time.perf_counter() - started_at) * 1000
        )

        _MONITOR.complete_run(
            run_id=run_id,
            task_id=task_id,
            agent_name=node_name,
            agent_role=agent_role,
            output=output,
            duration_ms=duration_ms,
        )

        return output

    monitored_node.__name__ = f"monitored_{node_name}"
    monitored_node.__qualname__ = monitored_node.__name__

    return monitored_node
