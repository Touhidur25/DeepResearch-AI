
from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.research_planner import RESEARCH_PLANNER_PROMPT
from app.schemas.research_plan import ResearchPlan


def generate_research_plan(
    state: ResearchState,
) -> dict:
    """
    Generate a structured research plan using Groq JSON mode.

    Returns research questions, subtopics and search queries.
    """

    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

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

    planner_chain = (
        RESEARCH_PLANNER_PROMPT | structured_llm
    )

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
                state.get("additional_instructions")
                or "None"
            ),
        }
    )

    return plan.model_dump()
