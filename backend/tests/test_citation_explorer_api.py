
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes import citation_explorer
from app.core.dependencies import get_current_active_user
from app.db.session import get_db


PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
USER_ID = uuid.uuid4()
CITATION_ID = "citation-test-123"


@pytest.fixture
def api_client(monkeypatch):
    app = FastAPI()
    app.include_router(citation_explorer.router, prefix="/api/v1")

    db = MagicMock()
    user = SimpleNamespace(id=USER_ID)

    app.dependency_overrides[get_current_active_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db

    task_service = MagicMock()
    task_service.get_task.return_value = SimpleNamespace(
        id=TASK_ID,
        status="completed",
    )

    citation_service = MagicMock()
    citation_service.list_citations.return_value = {
        "task_id": str(TASK_ID),
        "total": 0,
        "citations": [],
    }
    citation_service.list_claims.return_value = {
        "task_id": str(TASK_ID),
        "total": 0,
        "claims": [],
    }
    citation_service.get_citation.return_value = {
        "task_id": str(TASK_ID),
        "citation_id": CITATION_ID,
        "source_id": "source-1",
        "quote": "An exact supporting quote.",
        "validation_status": "verified",
        "claims_count": 1,
        "claims": [],
    }
    citation_service.get_evidence.return_value = {
        "task_id": str(TASK_ID),
        "citation_id": CITATION_ID,
        "source_id": "source-1",
        "quote": "An exact supporting quote.",
        "validation_status": "verified",
        "is_valid": True,
        "extracted_content_available": True,
    }

    class FakeResearchTaskService:
        def __init__(self, database):
            self.db = database

        def get_task(self, **kwargs):
            return task_service.get_task(**kwargs)

    class FakeCitationExplorerService:
        def __init__(self, database):
            self.db = database

        def list_citations(self, **kwargs):
            return citation_service.list_citations(**kwargs)

        def list_claims(self, **kwargs):
            return citation_service.list_claims(**kwargs)

        def get_citation(self, **kwargs):
            return citation_service.get_citation(**kwargs)

        def get_evidence(self, **kwargs):
            return citation_service.get_evidence(**kwargs)

    monkeypatch.setattr(
        citation_explorer,
        "ResearchTaskService",
        FakeResearchTaskService,
    )
    monkeypatch.setattr(
        citation_explorer,
        "CitationExplorerService",
        FakeCitationExplorerService,
    )

    client = TestClient(app)

    return SimpleNamespace(
        client=client,
        app=app,
        db=db,
        user=user,
        task_service=task_service,
        citation_service=citation_service,
    )


def citation_url():
    return (
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/tasks/{TASK_ID}/citations"
    )


def test_list_citations_success(api_client):
    response = api_client.client.get(citation_url())

    assert response.status_code == 200
    assert response.json()["task_id"] == str(TASK_ID)
    assert response.json()["total"] == 0


def test_list_claims_success(api_client):
    response = api_client.client.get(
        f"{citation_url()}/claims"
    )

    assert response.status_code == 200
    assert response.json()["claims"] == []


def test_get_citation_success(api_client):
    response = api_client.client.get(
        f"{citation_url()}/{CITATION_ID}"
    )

    assert response.status_code == 200
    assert response.json()["citation_id"] == CITATION_ID
    assert response.json()["validation_status"] == "verified"


def test_get_citation_evidence_success(api_client):
    response = api_client.client.get(
        f"{citation_url()}/{CITATION_ID}/evidence"
    )

    assert response.status_code == 200
    assert response.json()["is_valid"] is True
    assert response.json()["extracted_content_available"] is True


def test_task_ownership_is_checked(api_client):
    api_client.client.get(citation_url())

    api_client.task_service.get_task.assert_called_once_with(
        task_id=TASK_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


def test_incomplete_task_returns_409(api_client):
    api_client.task_service.get_task.return_value = (
        SimpleNamespace(
            id=TASK_ID,
            status="running",
        )
    )

    response = api_client.client.get(citation_url())

    assert response.status_code == 409
    assert "completed" in response.json()["detail"].lower()


@pytest.mark.parametrize(
    "endpoint",
    [
        "",
        "/claims",
        f"/{CITATION_ID}",
        f"/{CITATION_ID}/evidence",
    ],
)
def test_incomplete_task_blocks_all_endpoints(
    api_client,
    endpoint,
):
    api_client.task_service.get_task.return_value = (
        SimpleNamespace(
            id=TASK_ID,
            status="pending",
        )
    )

    response = api_client.client.get(
        f"{citation_url()}{endpoint}"
    )

    assert response.status_code == 409


def test_missing_citation_returns_404(api_client):
    api_client.citation_service.get_citation.side_effect = (
        LookupError("Citation not found.")
    )

    response = api_client.client.get(
        f"{citation_url()}/missing-citation"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Citation not found."


def test_missing_evidence_citation_returns_404(api_client):
    api_client.citation_service.get_evidence.side_effect = (
        LookupError("Citation not found.")
    )

    response = api_client.client.get(
        f"{citation_url()}/missing-citation/evidence"
    )

    assert response.status_code == 404


def test_missing_research_result_returns_404(api_client):
    api_client.citation_service.list_citations.side_effect = (
        LookupError("Research result not found.")
    )

    response = api_client.client.get(citation_url())

    assert response.status_code == 404


def test_invalid_research_result_returns_422(api_client):
    api_client.citation_service.list_citations.side_effect = (
        ValueError("Invalid research result payload.")
    )

    response = api_client.client.get(citation_url())

    assert response.status_code == 422


def test_database_session_is_passed_to_services(api_client):
    api_client.client.get(citation_url())

    api_client.task_service.get_task.assert_called_once()
    api_client.citation_service.list_citations.assert_called_once_with(
        task_id=TASK_ID,
    )


def test_citation_detail_receives_correct_identifiers(api_client):
    api_client.client.get(
        f"{citation_url()}/{CITATION_ID}"
    )

    api_client.citation_service.get_citation.assert_called_once_with(
        task_id=TASK_ID,
        citation_id=CITATION_ID,
    )


def test_evidence_receives_correct_identifiers(api_client):
    api_client.client.get(
        f"{citation_url()}/{CITATION_ID}/evidence"
    )

    api_client.citation_service.get_evidence.assert_called_once_with(
        task_id=TASK_ID,
        citation_id=CITATION_ID,
    )
