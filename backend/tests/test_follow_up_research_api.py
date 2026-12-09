
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.main import app
from app.services.follow_up_research_service import (
    FollowUpOriginalTaskNotCompletedError,
    FollowUpOriginalTaskNotFoundError,
    FollowUpProjectNotFoundError,
    FollowUpResearchResultNotFoundError,
)
from app.services.research_task_dispatch_service import TaskDispatchError
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
)


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
ORIGINAL_TASK_ID = uuid.uuid4()
FOLLOW_UP_TASK_ID = uuid.uuid4()
FOLLOW_UP_ID = uuid.uuid4()

CREATED_AT = datetime.now(timezone.utc)


def make_user():
    return SimpleNamespace(
        id=USER_ID,
        email="api-test@example.com",
        is_active=True,
    )


def make_task(
    task_id=ORIGINAL_TASK_ID,
    project_id=PROJECT_ID,
    status="completed",
):
    return SimpleNamespace(
        id=task_id,
        project_id=project_id,
        status=status,
    )


def make_follow_up():
    return SimpleNamespace(
        id=FOLLOW_UP_ID,
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        follow_up_task_id=FOLLOW_UP_TASK_ID,
        question="Explore the unresolved research questions.",
        created_at=CREATED_AT,
    )


class FakeDB:
    def __init__(self):
        self.tasks = []

    def scalars(self, statement):
        result = MagicMock()
        result.all.return_value = self.tasks
        return result


@pytest.fixture
def api_client():
    user = make_user()
    db = FakeDB()

    app.dependency_overrides[get_current_active_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db

    with TestClient(app) as client:
        yield client, db

    app.dependency_overrides.clear()


@pytest.fixture
def base_url():
    return (
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/tasks/{ORIGINAL_TASK_ID}/follow-ups"
    )


def test_create_follow_up_success(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(),
    )

    follow_up = make_follow_up()
    queued_task = make_task(
        task_id=FOLLOW_UP_TASK_ID,
        status="queued",
    )

    create_mock = MagicMock(
        return_value=(follow_up, queued_task)
    )

    monkeypatch.setattr(
        FollowUpResearchService,
        "create_follow_up",
        create_mock,
    )

    response = client.post(
        base_url,
        json={
            "question": "Explore the unresolved research questions."
        },
    )

    assert response.status_code == 202

    data = response.json()

    assert data["task_id"] == str(FOLLOW_UP_TASK_ID)
    assert data["status"] == "queued"
    assert data["follow_up"]["id"] == str(FOLLOW_UP_ID)
    assert data["follow_up"]["project_id"] == str(PROJECT_ID)
    assert data["follow_up"]["original_task_id"] == str(
        ORIGINAL_TASK_ID
    )
    assert data["follow_up"]["follow_up_task_id"] == str(
        FOLLOW_UP_TASK_ID
    )

    create_mock.assert_called_once()


def test_create_follow_up_invalid_short_question(
    api_client,
    base_url,
):
    client, _ = api_client

    response = client.post(
        base_url,
        json={"question": "abc"},
    )

    assert response.status_code == 422


def test_create_follow_up_missing_original_task(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService

    client, _ = api_client

    def raise_not_found(self, **kwargs):
        raise ResearchTaskNotFoundError("Task not found.")

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        raise_not_found,
    )

    response = client.post(
        base_url,
        json={
            "question": "Explore the unresolved research questions."
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Research task not found."


def test_create_follow_up_missing_project(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService

    client, _ = api_client

    def raise_project_not_found(self, **kwargs):
        raise ResearchProjectNotFoundError("Project not found.")

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        raise_project_not_found,
    )

    response = client.post(
        base_url,
        json={
            "question": "Explore the unresolved research questions."
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Research project not found."


def test_create_follow_up_parent_not_completed(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(),
    )

    def raise_not_completed(self, **kwargs):
        raise FollowUpOriginalTaskNotCompletedError(
            "Original research task must be completed."
        )

    monkeypatch.setattr(
        FollowUpResearchService,
        "create_follow_up",
        raise_not_completed,
    )

    response = client.post(
        base_url,
        json={
            "question": "Explore the unresolved research questions."
        },
    )

    assert response.status_code == 409
    assert "completed" in response.json()["detail"].lower()


def test_create_follow_up_missing_research_result(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(),
    )

    def raise_result_missing(self, **kwargs):
        raise FollowUpResearchResultNotFoundError(
            "Original research result not found."
        )

    monkeypatch.setattr(
        FollowUpResearchService,
        "create_follow_up",
        raise_result_missing,
    )

    response = client.post(
        base_url,
        json={
            "question": "Explore the unresolved research questions."
        },
    )

    assert response.status_code == 409
    assert "result" in response.json()["detail"].lower()


def test_create_follow_up_dispatch_failure(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(),
    )

    def raise_dispatch_error(self, **kwargs):
        raise TaskDispatchError("Unable to queue follow-up task.")

    monkeypatch.setattr(
        FollowUpResearchService,
        "create_follow_up",
        raise_dispatch_error,
    )

    response = client.post(
        base_url,
        json={
            "question": "Explore the unresolved research questions."
        },
    )

    assert response.status_code == 503
    assert "queue" in response.json()["detail"].lower()


def test_list_follow_ups_success(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, db = api_client

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(),
    )

    follow_up = make_follow_up()

    monkeypatch.setattr(
        FollowUpResearchService,
        "get_follow_ups_for_task",
        lambda self, **kwargs: [follow_up],
    )

    db.tasks = [
        make_task(
            task_id=FOLLOW_UP_TASK_ID,
            status="queued",
        )
    ]

    response = client.get(base_url)

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == str(FOLLOW_UP_ID)
    assert data[0]["original_task_id"] == str(ORIGINAL_TASK_ID)
    assert data[0]["follow_up_task_id"] == str(FOLLOW_UP_TASK_ID)
    assert data[0]["status"] == "queued"


def test_list_follow_ups_empty(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(),
    )

    monkeypatch.setattr(
        FollowUpResearchService,
        "get_follow_ups_for_task",
        lambda self, **kwargs: [],
    )

    response = client.get(base_url)

    assert response.status_code == 200
    assert response.json() == []


def test_list_follow_ups_parent_not_found(
    api_client,
    base_url,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService

    client, _ = api_client

    def raise_not_found(self, **kwargs):
        raise ResearchTaskNotFoundError("Task not found.")

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        raise_not_found,
    )

    response = client.get(base_url)

    assert response.status_code == 404


def test_get_follow_up_success(
    api_client,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    url = (
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}"
    )

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(
            task_id=FOLLOW_UP_TASK_ID,
        ),
    )

    follow_up = make_follow_up()

    monkeypatch.setattr(
        FollowUpResearchService,
        "get_follow_up",
        lambda self, **kwargs: follow_up,
    )

    response = client.get(url)

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(FOLLOW_UP_ID)
    assert data["follow_up_task_id"] == str(FOLLOW_UP_TASK_ID)
    assert data["original_task_id"] == str(ORIGINAL_TASK_ID)


def test_get_follow_up_relationship_not_found(
    api_client,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    url = (
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}"
    )

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(
            task_id=FOLLOW_UP_TASK_ID,
        ),
    )

    monkeypatch.setattr(
        FollowUpResearchService,
        "get_follow_up",
        lambda self, **kwargs: None,
    )

    response = client.get(url)

    assert response.status_code == 404
    assert response.json()["detail"] == "Follow-up research not found."


def test_get_follow_up_task_from_another_project(
    api_client,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService

    client, _ = api_client

    other_project_id = uuid.uuid4()

    url = (
        f"/api/v1/research-projects/{other_project_id}"
        f"/follow-ups/{FOLLOW_UP_TASK_ID}"
    )

    def raise_project_not_found(self, **kwargs):
        raise ResearchProjectNotFoundError("Project not found.")

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        raise_project_not_found,
    )

    response = client.get(url)

    assert response.status_code == 404


def test_get_follow_up_unrelated_task(
    api_client,
    monkeypatch,
):
    from app.services.research_task_service import ResearchTaskService
    from app.services.follow_up_research_service import FollowUpResearchService

    client, _ = api_client

    unrelated_task_id = uuid.uuid4()

    url = (
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/follow-ups/{unrelated_task_id}"
    )

    monkeypatch.setattr(
        ResearchTaskService,
        "get_task",
        lambda self, **kwargs: make_task(
            task_id=unrelated_task_id,
        ),
    )

    monkeypatch.setattr(
        FollowUpResearchService,
        "get_follow_up",
        lambda self, **kwargs: None,
    )

    response = client.get(url)

    assert response.status_code == 404
