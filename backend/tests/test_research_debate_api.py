
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.api.v1.routes.research_debates as route_module
from app.services.research_debate_service import (
    ResearchDebateNotFoundError,
    ResearchDebateTaskNotCompletedError,
    ResearchResultNotFoundError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
)


PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
USER_ID = uuid.uuid4()
DEBATE_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)
DB = MagicMock()

DEBATE = SimpleNamespace(
    id=DEBATE_ID,
    task_id=TASK_ID,
    proposition="AI improves research quality",
    focus=None,
    status="completed",
    result={},
    error_message=None,
    created_at=None,
    updated_at=None,
    completed_at=None,
)


@pytest.fixture
def api_service(monkeypatch):
    service = MagicMock()
    service.create_and_run_debate.return_value = DEBATE
    service.get_debates.return_value = {
        "items": [DEBATE],
        "total": 1,
        "offset": 0,
        "limit": 20,
    }
    service.get_debate.return_value = DEBATE

    class FakeResearchDebateService:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchDebateService",
        FakeResearchDebateService,
    )

    return service


def test_create_debate_endpoint_returns_result(
    api_service,
):
    debate_data = SimpleNamespace(
        proposition="AI improves research quality",
        focus="Research productivity",
    )

    result = route_module.create_research_debate(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        debate_data=debate_data,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result is DEBATE

    api_service.create_and_run_debate.assert_called_once_with(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        user_id=USER_ID,
        debate_data=debate_data,
    )


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (
            ResearchProjectNotFoundError("Project not found."),
            404,
        ),
        (
            ResearchTaskNotFoundError("Task not found."),
            404,
        ),
        (
            ResearchResultNotFoundError(
                "Research result is not available."
            ),
            404,
        ),
        (
            ResearchDebateTaskNotCompletedError(
                "Research task is not completed."
            ),
            409,
        ),
    ],
)
def test_create_debate_endpoint_maps_service_errors(
    api_service,
    error,
    expected_status,
):
    api_service.create_and_run_debate.side_effect = error

    debate_data = SimpleNamespace(
        proposition="AI improves research quality",
        focus=None,
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.create_research_debate(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            debate_data=debate_data,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == expected_status


def test_get_debates_endpoint_returns_history(
    api_service,
):
    result = route_module.get_research_debates(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        offset=5,
        limit=10,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result["total"] == 1

    api_service.get_debates.assert_called_once_with(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        user_id=USER_ID,
        offset=5,
        limit=10,
    )


@pytest.mark.parametrize(
    "error",
    [
        ResearchProjectNotFoundError("Project not found."),
        ResearchTaskNotFoundError("Task not found."),
    ],
)
def test_get_debates_endpoint_returns_404_for_unowned_task(
    api_service,
    error,
):
    api_service.get_debates.side_effect = error

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_debates(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            offset=0,
            limit=20,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404


def test_get_debate_endpoint_returns_detail(
    api_service,
):
    result = route_module.get_research_debate(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        debate_id=DEBATE_ID,
        current_user=CURRENT_USER,
        db=DB,
    )

    assert result is DEBATE

    api_service.get_debate.assert_called_once_with(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        debate_id=DEBATE_ID,
        user_id=USER_ID,
    )


def test_get_debate_endpoint_returns_404_when_missing(
    api_service,
):
    api_service.get_debate.side_effect = (
        ResearchDebateNotFoundError(
            "Research debate not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_debate(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            debate_id=DEBATE_ID,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404


@pytest.mark.parametrize(
    "error",
    [
        ResearchProjectNotFoundError("Project not found."),
        ResearchTaskNotFoundError("Task not found."),
    ],
)
def test_get_debate_endpoint_checks_task_ownership(
    api_service,
    error,
):
    api_service.get_debate.side_effect = error

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_debate(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            debate_id=DEBATE_ID,
            current_user=CURRENT_USER,
            db=DB,
        )

    assert exc_info.value.status_code == 404
