
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.services.research_debate_service as service_module
from app.services.research_debate_service import (
    ResearchDebateNotFoundError,
    ResearchDebateService,
    ResearchDebateTaskNotCompletedError,
    ResearchResultNotFoundError,
)
from app.services.research_task_service import (
    ResearchTaskNotFoundError,
)


PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
USER_ID = uuid.uuid4()
DEBATE_ID = uuid.uuid4()

RESEARCH_RESULT = {
    "topic": "Artificial Intelligence",
    "source_summaries": [
        {
            "source_id": "source-1",
            "summary": "Example research summary.",
            "extracted_content": (
                "Artificial intelligence can support research."
            ),
        }
    ],
    "verified_findings": [],
    "contradictions": [],
}

DEBATE_RESULT = {
    "pro": {"position": "pro", "arguments": []},
    "con": {"position": "con", "arguments": []},
    "rebuttals": {
        "pro_rebuttals": [],
        "con_rebuttals": [],
    },
    "verdict": {
        "winner": "pro",
        "pro_score": 8,
        "con_score": 6,
    },
}


def make_debate(
    status="pending",
    result=None,
    proposition="AI improves research quality",
    focus=None,
):
    return SimpleNamespace(
        id=DEBATE_ID,
        task_id=TASK_ID,
        proposition=proposition,
        focus=focus,
        status=status,
        result=result or {},
        error_message=None,
        created_at=None,
        updated_at=None,
        completed_at=None,
    )


@pytest.fixture
def service_dependencies(monkeypatch):
    db = MagicMock()

    task = SimpleNamespace(
        id=TASK_ID,
        topic="Artificial Intelligence",
        status="completed",
    )

    debate = make_debate()

    debate_repository = MagicMock()

    def create_debate(
        task_id,
        proposition,
        focus=None,
    ):
        debate.task_id = task_id
        debate.proposition = proposition
        debate.focus = focus
        return debate

    debate_repository.create.side_effect = create_debate
    debate_repository.get_by_id.return_value = debate
    debate_repository.get_by_task.return_value = [debate]
    debate_repository.count_by_task.return_value = 1
    debate_repository.update.side_effect = lambda item: item

    result_repository = MagicMock()
    result_repository.get_by_task.return_value = SimpleNamespace(
        result=RESEARCH_RESULT,
    )

    task_service = MagicMock()
    task_service.get_task.return_value = task

    class FakeDebateRepository:
        def __init__(self, session):
            self.db = session

        def __getattr__(self, name):
            return getattr(debate_repository, name)

    class FakeResearchResultRepository:
        def __init__(self, session):
            self.db = session

        def __getattr__(self, name):
            return getattr(result_repository, name)

    class FakeResearchTaskService:
        def __init__(self, session):
            self.db = session

        def __getattr__(self, name):
            return getattr(task_service, name)

    monkeypatch.setattr(
        service_module,
        "ResearchDebateRepository",
        FakeDebateRepository,
    )
    monkeypatch.setattr(
        service_module,
        "ResearchResultRepository",
        FakeResearchResultRepository,
    )
    monkeypatch.setattr(
        service_module,
        "ResearchTaskService",
        FakeResearchTaskService,
    )

    agent = MagicMock(return_value=DEBATE_RESULT)

    monkeypatch.setattr(
        service_module,
        "run_debate_agents",
        agent,
    )

    service = ResearchDebateService(db)

    return {
        "service": service,
        "db": db,
        "task": task,
        "debate": debate,
        "debate_repository": debate_repository,
        "result_repository": result_repository,
        "task_service": task_service,
        "agent": agent,
    }


def test_create_and_run_debate_persists_successful_result(
    service_dependencies,
):
    dependencies = service_dependencies
    service = dependencies["service"]
    debate = dependencies["debate"]

    debate_data = SimpleNamespace(
        proposition="AI improves research quality",
        focus="Research productivity",
    )

    result = service.create_and_run_debate(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        user_id=USER_ID,
        debate_data=debate_data,
    )

    assert result is debate
    assert debate.status == "completed"
    assert debate.result == DEBATE_RESULT
    assert debate.error_message is None
    assert debate.completed_at is not None

    dependencies["task_service"].get_task.assert_called_once_with(
        task_id=TASK_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    dependencies[
        "result_repository"
    ].get_by_task.assert_called_once_with(TASK_ID)

    dependencies["agent"].assert_called_once_with(
        topic=dependencies["task"].topic,
        proposition=debate_data.proposition,
        focus=debate_data.focus,
        research_result=RESEARCH_RESULT,
    )

    assert dependencies["db"].commit.call_count == 2


def test_create_and_run_debate_rejects_incomplete_task(
    service_dependencies,
):
    dependencies = service_dependencies
    dependencies["task"].status = "running"

    debate_data = SimpleNamespace(
        proposition="AI improves research quality",
        focus=None,
    )

    with pytest.raises(
        ResearchDebateTaskNotCompletedError,
    ):
        dependencies["service"].create_and_run_debate(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            user_id=USER_ID,
            debate_data=debate_data,
        )

    dependencies[
        "debate_repository"
    ].create.assert_not_called()

    dependencies["agent"].assert_not_called()


def test_create_and_run_debate_rejects_missing_research_result(
    service_dependencies,
):
    dependencies = service_dependencies

    dependencies[
        "result_repository"
    ].get_by_task.return_value = None

    debate_data = SimpleNamespace(
        proposition="AI improves research quality",
        focus=None,
    )

    with pytest.raises(ResearchResultNotFoundError):
        dependencies["service"].create_and_run_debate(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            user_id=USER_ID,
            debate_data=debate_data,
        )

    dependencies[
        "debate_repository"
    ].create.assert_not_called()

    dependencies["agent"].assert_not_called()


def test_create_and_run_debate_marks_failed_when_agent_fails(
    service_dependencies,
):
    dependencies = service_dependencies

    dependencies["agent"].side_effect = RuntimeError(
        "Mocked Groq execution failure."
    )

    debate_data = SimpleNamespace(
        proposition="AI improves research quality",
        focus=None,
    )

    result = dependencies["service"].create_and_run_debate(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        user_id=USER_ID,
        debate_data=debate_data,
    )

    assert result.status == "failed"
    assert result.error_message == (
        "Debate execution failed. Please try again."
    )
    assert result.result == {}
    dependencies["db"].rollback.assert_called_once()


def test_get_debates_returns_paginated_history(
    service_dependencies,
):
    dependencies = service_dependencies

    result = dependencies["service"].get_debates(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        user_id=USER_ID,
        offset=5,
        limit=10,
    )

    assert result == {
        "items": [dependencies["debate"]],
        "total": 1,
        "offset": 5,
        "limit": 10,
    }

    dependencies["task_service"].get_task.assert_called_once_with(
        task_id=TASK_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    dependencies[
        "debate_repository"
    ].get_by_task.assert_called_once_with(
        task_id=TASK_ID,
        offset=5,
        limit=10,
    )

    dependencies[
        "debate_repository"
    ].count_by_task.assert_called_once_with(TASK_ID)


def test_get_debate_returns_existing_debate(
    service_dependencies,
):
    dependencies = service_dependencies

    result = dependencies["service"].get_debate(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        debate_id=DEBATE_ID,
        user_id=USER_ID,
    )

    assert result is dependencies["debate"]

    dependencies[
        "debate_repository"
    ].get_by_id.assert_called_once_with(
        debate_id=DEBATE_ID,
        task_id=TASK_ID,
    )


def test_get_debate_raises_when_debate_does_not_exist(
    service_dependencies,
):
    dependencies = service_dependencies

    dependencies[
        "debate_repository"
    ].get_by_id.return_value = None

    with pytest.raises(
        ResearchDebateNotFoundError,
        match="Research debate not found",
    ):
        dependencies["service"].get_debate(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            debate_id=DEBATE_ID,
            user_id=USER_ID,
        )


def test_get_debates_propagates_task_ownership_error(
    service_dependencies,
):
    dependencies = service_dependencies

    dependencies[
        "task_service"
    ].get_task.side_effect = ResearchTaskNotFoundError(
        "Task not found."
    )

    with pytest.raises(ResearchTaskNotFoundError):
        dependencies["service"].get_debates(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            user_id=USER_ID,
        )

    dependencies[
        "debate_repository"
    ].get_by_task.assert_not_called()
