
import json
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.research_planner import RESEARCH_PLANNER_PROMPT
from app.schemas.research_plan import ResearchPlan


def _format_project_memory_context(state: ResearchState) -> str:
    """
    Format retrieved project memories for the research planner.

    Memories are historical context only. They are not verified
    evidence for the current research task.
    """

    memories = state.get("project_memory_context") or []

    if not isinstance(memories, list):
        return "[]"

    formatted_memories = []

    for memory in memories[:8]:
        if not isinstance(memory, dict):
            continue

        content = memory.get("content")

        if not isinstance(content, str) or not content.strip():
            continue

        try:
            confidence = float(memory.get("confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0

        try:
            similarity = float(memory.get("similarity", 0.0))
        except (TypeError, ValueError):
            similarity = 0.0

        formatted_memories.append(
            {
                "memory_type": str(
                    memory.get("memory_type", "context")
                ),
                "content": content.strip()[:1000],
                "confidence": max(0.0, min(1.0, confidence)),
                "similarity": max(0.0, min(1.0, similarity)),
            }
        )

    return json.dumps(
        formatted_memories,
        ensure_ascii=False,
        default=str,
    )


def _format_follow_up_context(state: ResearchState) -> str:
    """
    Format original research context for follow-up planning.

    Original research is historical context only. It must never
    replace fresh source research or verification.
    """

    context = state.get("follow_up_context") or {}

    if not isinstance(context, dict) or not context:
        return "{}"

    text_fields = (
        "original_task_id",
        "original_topic",
    )

    list_fields = (
        "verified_findings",
        "conclusions",
        "source_summaries",
        "unanswered_questions",
        "evidence_gaps",
        "methodological_gaps",
        "understudied_areas",
    )

    formatted_context: dict[str, Any] = {}

    for field in text_fields:
        value = context.get(field)

        if isinstance(value, str) and value.strip():
            formatted_context[field] = value.strip()[:1000]

    for field in list_fields:
        values = context.get(field)

        if not isinstance(values, list):
            continue

        formatted_items = []

        for item in values[:12]:
            if isinstance(item, str):
                normalized = " ".join(item.split())

                if normalized:
                    formatted_items.append(normalized[:1500])

                continue

            if not isinstance(item, dict):
                continue

            normalized_item = {}

            for key, value in item.items():
                if isinstance(value, str):
                    normalized = " ".join(value.split())

                    if normalized:
                        normalized_item[str(key)] = normalized[:1500]

                elif isinstance(value, (int, float, bool)):
                    normalized_item[str(key)] = value

            if normalized_item:
                formatted_items.append(normalized_item)

        formatted_context[field] = formatted_items

    formatted_context["historical_context_only"] = True

    return json.dumps(
        formatted_context,
        ensure_ascii=False,
        default=str,
    )


def generate_research_plan(state: ResearchState) -> dict:
    """
    Generate a structured research plan using Groq JSON mode.

    Uses relevant project memories and previous research context
    as historical planning context.
    """

    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    llm = ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.2,
        max_retries=2,
    )

    structured_llm = llm.with_structured_output(
        ResearchPlan,
        method="json_mode",
    )

    planner_chain = RESEARCH_PLANNER_PROMPT | structured_llm

    plan = planner_chain.invoke(
        {
            "topic": state["topic"],
            "depth": state.get("depth", "beginner"),
            "mode": state.get("mode", "quick"),
            "output_language": state.get(
                "output_language",
                "english",
            ),
            "max_sources": state.get("max_sources", 10),
            "additional_instructions": (
                state.get("additional_instructions") or "None"
            ),
            "project_memory_context": (
                _format_project_memory_context(state)
            ),
            "is_follow_up": (
                "true"
                if state.get("is_follow_up", False)
                else "false"
            ),
            "follow_up_context": (
                _format_follow_up_context(state)
            ),
        }
    )

    return plan.model_dump()
