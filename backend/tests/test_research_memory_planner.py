
from unittest.mock import patch

import pytest
from langchain_core.runnables import RunnableLambda

from app.agents import planner
from app.schemas.research_plan import ResearchPlan


@pytest.fixture
def sample_plan():
    return ResearchPlan(
        research_questions=[
            "What are the main research challenges?",
            "What methods are currently used?",
            "What are the remaining research gaps?",
        ],
        subtopics=[
            "Research background",
            "Existing methods",
            "Research limitations",
        ],
        search_queries=[
            "research challenges and limitations",
            "existing research methods",
            "recent research developments",
        ],
    )


def test_format_project_memory_context():
    state = {
        "project_memory_context": [
            {
                "memory_type": "finding",
                "content": "Previous research identified scalability issues.",
                "confidence": 0.95,
                "similarity": 0.88,
            }
        ]
    }

    result = planner._format_project_memory_context(state)

    assert "scalability issues" in result
    assert '"memory_type": "finding"' in result
    assert '"confidence": 0.95' in result


def test_format_project_memory_context_without_memories():
    result = planner._format_project_memory_context(
        {"project_memory_context": []}
    )

    assert result == "[]"


def test_format_project_memory_context_ignores_invalid_entries():
    state = {
        "project_memory_context": [
            None,
            "invalid memory",
            {
                "memory_type": "context",
                "content": "  Previous research context  ",
                "confidence": "invalid",
                "similarity": None,
            },
        ]
    }

    result = planner._format_project_memory_context(state)

    assert "Previous research context" in result
    assert "invalid memory" not in result
    assert '"confidence": 0.0' in result
    assert '"similarity": 0.0' in result


def test_generate_research_plan_includes_project_memories(
    monkeypatch,
    sample_plan,
):
    captured_prompt = {}

    def fake_invoke(prompt_value):
        captured_prompt["messages"] = prompt_value.messages
        return sample_plan

    class FakeLLM:
        def with_structured_output(self, schema, method=None):
            assert schema is ResearchPlan
            assert method == "json_mode"

            return RunnableLambda(fake_invoke)

    monkeypatch.setattr(
        planner,
        "ChatGroq",
        lambda **kwargs: FakeLLM(),
    )
    monkeypatch.setattr(planner.settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(planner.settings, "GROQ_MODEL", "test-model")

    state = {
        "topic": "AI research automation",
        "depth": "advanced",
        "mode": "deep",
        "output_language": "english",
        "max_sources": 15,
        "additional_instructions": None,
        "project_memory_context": [
            {
                "memory_type": "finding",
                "content": "Previous research identified scalability issues.",
                "confidence": 0.95,
                "similarity": 0.88,
            }
        ],
    }

    result = planner.generate_research_plan(state)

    combined_prompt = "\n".join(
        message.content
        for message in captured_prompt["messages"]
    )

    assert "Previous research identified scalability issues." in combined_prompt
    assert "historical" in combined_prompt.lower()
    assert result == sample_plan.model_dump()


def test_generate_research_plan_without_project_memories(
    monkeypatch,
    sample_plan,
):
    captured_prompt = {}

    def fake_invoke(prompt_value):
        captured_prompt["messages"] = prompt_value.messages
        return sample_plan

    class FakeLLM:
        def with_structured_output(self, schema, method=None):
            return RunnableLambda(fake_invoke)

    monkeypatch.setattr(
        planner,
        "ChatGroq",
        lambda **kwargs: FakeLLM(),
    )
    monkeypatch.setattr(planner.settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(planner.settings, "GROQ_MODEL", "test-model")

    state = {
        "topic": "AI research automation",
        "project_memory_context": [],
    }

    planner.generate_research_plan(state)

    combined_prompt = "\n".join(
        message.content
        for message in captured_prompt["messages"]
    )

    assert "Historical project memory context (JSON):\n[]" in combined_prompt


def test_generate_research_plan_requires_api_key(monkeypatch):
    monkeypatch.setattr(planner.settings, "GROQ_API_KEY", " ")

    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        planner.generate_research_plan(
            {"topic": "AI research automation"}
        )
