
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes.follow_up_comparison import router
from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


PROJECT_ID = uuid.uuid4()
ORIGINAL_TASK_ID = uuid.uuid4()
FOLLOW_UP_TASK_ID = uuid.uuid4()
OTHER_PROJECT_ID = uuid.uuid4()
USER_ID = uuid.uuid4()


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def app(db):
    application = FastAPI()
    application.include_router(
        router,
        prefix="/api/v1",
    )

    user = SimpleNamespace(id=USER_ID)

    application.dependency_overrides[get_current_active_user] = (
        lambda: user
    )
    application.dependency_overrides[get_db] = (
        lambda: db
    )

    return application


@pytest.fixture
def client(app):
    return TestClient(app)


def _completed_task():
    return SimpleNamespace(
        id=FOLLOW_UP_TASK_ID,
        project_id=PROJECT_ID,
        status="completed",
    )


def _follow_up_record():
    return SimpleNamespace(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        follow_up_task_id=FOLLOW_UP_TASK_ID,
    )


def _comparison_payload():
    return {
        "new_findings": [
            {
                "finding": "AI improves industrial automation.",
                "evidence": [],
            }
        ],
        "conclusion_assessments": [
            {
                "original_conclusion": "AI adoption is increasing.",
                "status": "supported",
                "explanation": "New evidence supports it.",
                "related_findings": [],
            }
        ],
        "remaining_questions": [
            "What are the long-term effects?"
        ],
        "overall_summary": "The follow-up supports the conclusion.",
        "limitations": [],
    }


def _configure_success(db):
    db.scalar.side_effect = [
        _follow_up_record(),
        SimpleNamespace(
            task_id=FOLLOW_UP_TASK_ID,
            result={
                "follow_up_comparison": _comparison_payload(),
                "follow_up_comparison_completed": True,
                "follow_up_comparison_error": "",
            },
        ),
    ]


def test_get_follow_up_comparison_success(
    client,
    db,
    monkeypatch,
):
    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: _completed_task(),
    )

    _configure_success(db)

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["project_id"] == str(PROJECT_ID)
    assert data["original_task_id"] == str(ORIGINAL_TASK_ID)
    assert data["follow_up_task_id"] == str(FOLLOW_UP_TASK_ID)
    assert data["task_status"] == "completed"
    assert data["comparison_completed"] is True

    assert (
        data["comparison"]["new_findings"][0]["finding"]
        == "AI improves industrial automation."
    )


def test_get_comparison_returns_404_for_missing_project(
    client,
    monkeypatch,
):
    def get_task(self, **kwargs):
        raise ResearchProjectNotFoundError()

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        get_task,
    )

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 404


def test_get_comparison_returns_404_for_missing_task(
    client,
    monkeypatch,
):
    def get_task(self, **kwargs):
        raise ResearchTaskNotFoundError()

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        get_task,
    )

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 404


def test_get_comparison_returns_409_for_incomplete_task(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: SimpleNamespace(
            status="running"
        ),
    )

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 409


def test_get_comparison_returns_404_for_missing_relationship(
    client,
    db,
    monkeypatch,
):
    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: _completed_task(),
    )

    db.scalar.return_value = None

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 404


def test_get_comparison_returns_409_for_missing_result(
    client,
    db,
    monkeypatch,
):
    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: _completed_task(),
    )

    db.scalar.side_effect = [
        _follow_up_record(),
        None,
    ]

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 409


def test_get_comparison_returns_409_for_invalid_result_payload(
    client,
    db,
    monkeypatch,
):
    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: _completed_task(),
    )

    db.scalar.side_effect = [
        _follow_up_record(),
        SimpleNamespace(
            result=["invalid"],
        ),
    ]

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 409


def test_get_comparison_returns_409_when_comparison_missing(
    client,
    db,
    monkeypatch,
):
    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: _completed_task(),
    )

    db.scalar.side_effect = [
        _follow_up_record(),
        SimpleNamespace(
            result={
                "topic": "AI",
            },
        ),
    ]

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 409


def test_get_comparison_returns_incomplete_comparison_status(
    client,
    db,
    monkeypatch,
):
    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: _completed_task(),
    )

    db.scalar.side_effect = [
        _follow_up_record(),
        SimpleNamespace(
            result={
                "follow_up_comparison": {},
                "follow_up_comparison_completed": False,
                "follow_up_comparison_error": (
                    "Comparison generation failed."
                ),
            },
        ),
    ]

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["comparison_completed"] is False
    assert data["comparison_error"] == (
        "Comparison generation failed."
    )


def test_get_comparison_rejects_invalid_uuid(client):
    response = client.get(
        "/api/v1/research-projects/invalid"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 422


def test_get_comparison_uses_requested_project_and_task(
    client,
    db,
    monkeypatch,
):
    captured = {}

    def get_task(self, **kwargs):
        captured.update(kwargs)
        return _completed_task()

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        get_task,
    )

    _configure_success(db)

    response = client.get(
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}/comparison"
    )

    assert response.status_code == 200
    assert captured["project_id"] == PROJECT_ID
    assert captured["task_id"] == FOLLOW_UP_TASK_ID
    assert captured["user_id"] == USER_ID
