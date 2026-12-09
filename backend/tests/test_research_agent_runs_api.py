
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes import research_agent_runs
from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.services.research_agent_run_service import (
    ResearchAgentProjectNotFoundError,
    ResearchAgentRunNotFoundError,
    ResearchAgentTaskNotFoundError,
)


@pytest.fixture
def identifiers():
    return {
        "project_id": uuid.uuid4(),
        "task_id": uuid.uuid4(),
        "user_id": uuid.uuid4(),
        "run_id": uuid.uuid4(),
    }


@pytest.fixture
def api_client(identifiers):
    app = FastAPI()

    app.include_router(
        research_agent_runs.router,
        prefix="/api/v1",
    )

    current_user = MagicMock(spec=User)
    current_user.id = identifiers["user_id"]
    current_user.is_active = True

    app.dependency_overrides[get_current_active_user] = (
        lambda: current_user
    )
    app.dependency_overrides[get_db] = lambda: MagicMock()

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


def agent_runs_url(identifiers):
    return (
        f"/api/v1/research-projects/{identifiers['project_id']}"
        f"/tasks/{identifiers['task_id']}/agent-runs"
    )


def sample_agent_run(identifiers):
    now = datetime.now(timezone.utc)

    return {
        "id": identifiers["run_id"],
        "task_id": identifiers["task_id"],
        "agent_name": "plan_research",
        "agent_role": "Research Planner",
        "execution_type": "agent",
        "status": "completed",
        "current_activity": "Completed",
        "input_summary": '{"topic":"AI research"}',
        "output_summary": '{"summary":"Plan completed"}',
        "error_message": None,
        "error_type": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "started_at": now,
        "completed_at": now,
        "duration_ms": 1250,
        "run_metadata": {},
        "created_at": now,
        "updated_at": now,
    }


def test_get_agent_runs_returns_paginated_results(
    api_client,
    monkeypatch,
    identifiers,
):
    run = sample_agent_run(identifiers)

    service = MagicMock()
    service.get_runs.return_value = ([run], 1)

    monkeypatch.setattr(
        research_agent_runs,
        "ResearchAgentRunService",
        lambda db: service,
    )

    response = api_client.get(
        agent_runs_url(identifiers),
        params={"offset": 0, "limit": 20},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["task_id"] == str(identifiers["task_id"])
    assert data["total"] == 1
    assert len(data["runs"]) == 1
    assert data["runs"][0]["agent_name"] == "plan_research"
    assert data["runs"][0]["status"] == "completed"

    service.get_runs.assert_called_once_with(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        offset=0,
        limit=20,
    )


def test_get_agent_runs_returns_empty_list(
    api_client,
    monkeypatch,
):
    service = MagicMock()
    service.get_runs.return_value = ([], 0)

    monkeypatch.setattr(
        research_agent_runs,
        "ResearchAgentRunService",
        lambda db: service,
    )

    response = api_client.get(
        agent_runs_url({
            "project_id": uuid.uuid4(),
            "task_id": uuid.uuid4(),
        })
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["runs"] == []


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (ResearchAgentProjectNotFoundError("Project not found."), 404),
        (ResearchAgentTaskNotFoundError("Task not found."), 404),
    ],
)
def test_get_agent_runs_handles_ownership_errors(
    api_client,
    monkeypatch,
    identifiers,
    error,
    expected_status,
):
    service = MagicMock()
    service.get_runs.side_effect = error

    monkeypatch.setattr(
        research_agent_runs,
        "ResearchAgentRunService",
        lambda db: service,
    )

    response = api_client.get(agent_runs_url(identifiers))

    assert response.status_code == expected_status


def test_get_single_agent_run_returns_details(
    api_client,
    monkeypatch,
    identifiers,
):
    run = sample_agent_run(identifiers)

    service = MagicMock()
    service.get_run.return_value = run

    monkeypatch.setattr(
        research_agent_runs,
        "ResearchAgentRunService",
        lambda db: service,
    )

    response = api_client.get(
        f"{agent_runs_url(identifiers)}/{identifiers['run_id']}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(identifiers["run_id"])
    assert data["task_id"] == str(identifiers["task_id"])
    assert data["agent_name"] == "plan_research"
    assert data["duration_ms"] == 1250

    service.get_run.assert_called_once_with(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        run_id=identifiers["run_id"],
        user_id=identifiers["user_id"],
    )


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (ResearchAgentProjectNotFoundError("Project not found."), 404),
        (ResearchAgentTaskNotFoundError("Task not found."), 404),
        (ResearchAgentRunNotFoundError("Run not found."), 404),
    ],
)
def test_get_single_agent_run_handles_not_found_errors(
    api_client,
    monkeypatch,
    identifiers,
    error,
    expected_status,
):
    service = MagicMock()
    service.get_run.side_effect = error

    monkeypatch.setattr(
        research_agent_runs,
        "ResearchAgentRunService",
        lambda db: service,
    )

    response = api_client.get(
        f"{agent_runs_url(identifiers)}/{identifiers['run_id']}"
    )

    assert response.status_code == expected_status


def test_get_agent_runs_rejects_invalid_pagination(
    api_client,
    identifiers,
):
    response = api_client.get(
        agent_runs_url(identifiers),
        params={"offset": -1, "limit": 500},
    )

    assert response.status_code == 422

