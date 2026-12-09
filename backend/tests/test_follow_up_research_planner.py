
import json
from types import SimpleNamespace

import pytest

from app.agents import planner


def test_format_follow_up_context_returns_empty_json_without_context():
    result = planner._format_follow_up_context({})

    assert json.loads(result) == {}


def test_format_follow_up_context_formats_original_research():
    state = {
        "is_follow_up": True,
        "follow_up_context": {
            "original_task_id": "task-123",
            "original_topic": "Artificial Intelligence",
            "verified_findings": [
                {
                    "finding": "AI improves automation.",
                    "confidence": 0.95,
                }
            ],
            "conclusions": [
                "AI adoption is increasing."
            ],
            "unanswered_questions": [
                "What are the long-term effects?"
            ],
            "evidence_gaps": [
                "Limited longitudinal evidence."
            ],
        },
    }

    result = json.loads(
        planner._format_follow_up_context(state)
    )

    assert result["original_task_id"] == "task-123"
    assert result["original_topic"] == "Artificial Intelligence"
    assert result["historical_context_only"] is True

    assert len(result["verified_findings"]) == 1
    assert len(result["conclusions"]) == 1
    assert len(result["unanswered_questions"]) == 1
    assert len(result["evidence_gaps"]) == 1


def test_format_follow_up_context_handles_invalid_entries():
    state = {
        "follow_up_context": {
            "original_topic": "Research topic",
            "verified_findings": [
                None,
                123,
                {},
                {"finding": "Valid finding"},
            ],
            "unanswered_questions": "invalid",
            "evidence_gaps": None,
        }
    }

    result = json.loads(
        planner._format_follow_up_context(state)
    )

    assert result["original_topic"] == "Research topic"
    assert result["verified_findings"] == [
        {"finding": "Valid finding"}
    ]
    assert "unanswered_questions" not in result
    assert "evidence_gaps" not in result
    assert result["historical_context_only"] is True


def test_format_follow_up_context_limits_items_and_content():
    state = {
        "follow_up_context": {
            "original_topic": "A" * 2000,
            "unanswered_questions": [
                "Question " + str(index)
                for index in range(20)
            ],
            "verified_findings": [
                {
                    "finding": "F" * 2000,
                }
            ],
        }
    }

    result = json.loads(
        planner._format_follow_up_context(state)
    )

    assert len(result["original_topic"]) == 1000
    assert len(result["unanswered_questions"]) == 12
    assert len(
        result["verified_findings"][0]["finding"]
    ) == 1500


def test_normal_research_does_not_send_follow_up_context(
    monkeypatch,
):
    captured = {}

    class FakeChain:
        def invoke(self, inputs):
            captured.update(inputs)

            return SimpleNamespace(
                model_dump=lambda: {
                    "research_questions": ["Question 1"],
                    "subtopics": ["Subtopic 1"],
                    "search_queries": ["Search query 1"],
                }
            )

    class FakePrompt:
        def __or__(self, other):
            return FakeChain()

    class FakeLLM:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, *args, **kwargs):
            return object()

    monkeypatch.setattr(
        planner,
        "RESEARCH_PLANNER_PROMPT",
        FakePrompt(),
    )
    monkeypatch.setattr(
        planner,
        "ChatGroq",
        FakeLLM,
    )
    monkeypatch.setattr(
        planner.settings,
        "GROQ_API_KEY",
        "test-api-key",
    )

    result = planner.generate_research_plan(
        {
            "topic": "Artificial Intelligence",
            "is_follow_up": False,
        }
    )

    assert result["research_questions"] == ["Question 1"]
    assert captured["is_follow_up"] == "false"
    assert captured["follow_up_context"] == "{}"


def test_follow_up_research_sends_original_context(
    monkeypatch,
):
    captured = {}

    class FakeChain:
        def invoke(self, inputs):
            captured.update(inputs)

            return SimpleNamespace(
                model_dump=lambda: {
                    "research_questions": [
                        "What are the long-term effects?"
                    ],
                    "subtopics": ["Long-term impact"],
                    "search_queries": [
                        "Long-term AI impact studies"
                    ],
                }
            )

    class FakePrompt:
        def __or__(self, other):
            return FakeChain()

    class FakeLLM:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, *args, **kwargs):
            return object()

    monkeypatch.setattr(
        planner,
        "RESEARCH_PLANNER_PROMPT",
        FakePrompt(),
    )
    monkeypatch.setattr(
        planner,
        "ChatGroq",
        FakeLLM,
    )
    monkeypatch.setattr(
        planner.settings,
        "GROQ_API_KEY",
        "test-api-key",
    )

    result = planner.generate_research_plan(
        {
            "topic": "Long-term AI impact",
            "is_follow_up": True,
            "follow_up_context": {
                "original_topic": "Artificial Intelligence",
                "unanswered_questions": [
                    "What are the long-term effects?"
                ],
            },
        }
    )

    context = json.loads(captured["follow_up_context"])

    assert captured["is_follow_up"] == "true"
    assert context["original_topic"] == "Artificial Intelligence"
    assert context["unanswered_questions"] == [
        "What are the long-term effects?"
    ]
    assert context["historical_context_only"] is True

    assert result["research_questions"] == [
        "What are the long-term effects?"
    ]


def test_planner_preserves_project_memory_during_follow_up(
    monkeypatch,
):
    captured = {}

    class FakeChain:
        def invoke(self, inputs):
            captured.update(inputs)

            return SimpleNamespace(
                model_dump=lambda: {
                    "research_questions": ["Question"],
                    "subtopics": ["Subtopic"],
                    "search_queries": ["Query"],
                }
            )

    class FakePrompt:
        def __or__(self, other):
            return FakeChain()

    class FakeLLM:
        def __init__(self, **kwargs):
            pass

        def with_structured_output(self, *args, **kwargs):
            return object()

    monkeypatch.setattr(
        planner,
        "RESEARCH_PLANNER_PROMPT",
        FakePrompt(),
    )
    monkeypatch.setattr(
        planner,
        "ChatGroq",
        FakeLLM,
    )
    monkeypatch.setattr(
        planner.settings,
        "GROQ_API_KEY",
        "test-api-key",
    )

    planner.generate_research_plan(
        {
            "topic": "AI research",
            "is_follow_up": True,
            "project_memory_context": [
                {
                    "memory_type": "finding",
                    "content": "Previously explored AI adoption.",
                    "confidence": 0.9,
                    "similarity": 0.85,
                }
            ],
            "follow_up_context": {
                "original_topic": "AI adoption",
            },
        }
    )

    memories = json.loads(
        captured["project_memory_context"]
    )
    follow_up = json.loads(
        captured["follow_up_context"]
    )

    assert len(memories) == 1
    assert memories[0]["content"] == (
        "Previously explored AI adoption."
    )
    assert follow_up["original_topic"] == "AI adoption"


def test_planner_rejects_missing_groq_api_key(monkeypatch):
    monkeypatch.setattr(
        planner.settings,
        "GROQ_API_KEY",
        "",
    )

    with pytest.raises(
        RuntimeError,
        match="GROQ_API_KEY is not configured",
    ):
        planner.generate_research_plan(
            {
                "topic": "AI research",
            }
        )
