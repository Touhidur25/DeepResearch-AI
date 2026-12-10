
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes import source_explorer
from app.core.dependencies import get_current_active_user
from app.db.session import get_db


PROJECT_ID = uuid.uuid4()
TASK_ID = uuid.uuid4()
USER_ID = uuid.uuid4()


@pytest.fixture
def api_client(monkeypatch):
    app = FastAPI()
    app.include_router(
        source_explorer.router,
        prefix="/api/v1",
    )

    db = MagicMock()
    user = SimpleNamespace(id=USER_ID)

    app.dependency_overrides[get_current_active_user] = (
        lambda: user
    )
    app.dependency_overrides[get_db] = lambda: db

    task_service = MagicMock()
    task_service.get_task.return_value = SimpleNamespace(
        id=TASK_ID,
        status="completed",
    )

    source_service = MagicMock()

    source_service.list_sources.return_value = {
        "task_id": str(TASK_ID),
        "total": 1,
        "offset": 0,
        "limit": 20,
        "has_more": False,
        "sources": [
            {
                "source_id": "source-1",
                "title": "Research Source",
                "url": "https://example.com/research",
                "extracted_content_available": True,
                "findings_count": 1,
                "evidence_count": 1,
                "citation_count": 1,
            }
        ],
    }

    source_service.get_source.return_value = {
        "source_id": "source-1",
        "title": "Research Source",
        "url": "https://example.com/research",
        "assessment_reasons": [
            "Reliable research source",
        ],
        "source_limitations": [],
        "extracted_content_available": True,
        "findings_count": 1,
        "evidence_count": 1,
        "citation_count": 1,
    }

    source_service.get_source_findings.return_value = {
        "task_id": str(TASK_ID),
        "source_id": "source-1",
        "total": 1,
        "findings": [
            {
                "finding_index": 0,
                "finding": "Research finding.",
                "explanation": "Supporting explanation.",
                "confidence": "high",
                "verification_status": "verified",
                "verification_explanation": "Evidence matched.",
                "supporting_source_ids": ["source-1"],
                "verified_source_ids": ["source-1"],
                "unsupported_source_ids": [],
                "quote": "An exact supporting quote.",
                "evidence_status": "verified",
            }
        ],
    }

    source_service.get_source_content.return_value = {
        "task_id": str(TASK_ID),
        "source_id": "source-1",
        "title": "Research Source",
        "url": "https://example.com/research",
        "summary": "Research summary.",
        "extracted_content": "Full extracted source content.",
        "content_available": True,
    }

    class FakeResearchTaskService:
        def __init__(self, database):
            self.db = database

        def get_task(self, **kwargs):
            return task_service.get_task(**kwargs)

    class FakeSourceExplorerService:
        def __init__(self, database):
            self.db = database

        def list_sources(self, **kwargs):
            return source_service.list_sources(**kwargs)

        def get_source(self, **kwargs):
            return source_service.get_source(**kwargs)

        def get_source_findings(self, **kwargs):
            return source_service.get_source_findings(**kwargs)

        def get_source_content(self, **kwargs):
            return source_service.get_source_content(**kwargs)

    monkeypatch.setattr(
        source_explorer,
        "ResearchTaskService",
        FakeResearchTaskService,
    )
    monkeypatch.setattr(
        source_explorer,
        "SourceExplorerService",
        FakeSourceExplorerService,
    )

    client = TestClient(app)

    return SimpleNamespace(
        client=client,
        app=app,
        db=db,
        user=user,
        task_service=task_service,
        source_service=source_service,
    )


def sources_url():
    return (
        f"/api/v1/research-projects/{PROJECT_ID}"
        f"/tasks/{TASK_ID}/sources"
    )


def test_list_sources_success(api_client):
    response = api_client.client.get(sources_url())

    assert response.status_code == 200
    assert response.json()["task_id"] == str(TASK_ID)
    assert response.json()["total"] == 1
    assert response.json()["sources"][0]["source_id"] == "source-1"


def test_list_sources_passes_filters(api_client):
    response = api_client.client.get(
        sources_url(),
        params={
            "query": "research",
            "category": "academic_paper",
            "publisher_type": "Research organization",
            "min_credibility": 0.8,
            "min_relevance": 0.7,
            "offset": 2,
            "limit": 10,
        },
    )

    assert response.status_code == 200

    api_client.source_service.list_sources.assert_called_once_with(
        task_id=TASK_ID,
        query="research",
        category="academic_paper",
        publisher_type="Research organization",
        min_credibility=0.8,
        min_relevance=0.7,
        offset=2,
        limit=10,
    )


def test_get_source_success(api_client):
    response = api_client.client.get(
        f"{sources_url()}/source-1"
    )

    assert response.status_code == 200
    assert response.json()["source_id"] == "source-1"
    assert response.json()["title"] == "Research Source"


def test_get_source_findings_success(api_client):
    response = api_client.client.get(
        f"{sources_url()}/source-1/findings"
    )

    assert response.status_code == 200
    assert response.json()["source_id"] == "source-1"
    assert response.json()["total"] == 1
    assert response.json()["findings"][0]["evidence_status"] == (
        "verified"
    )


def test_get_source_content_success(api_client):
    response = api_client.client.get(
        f"{sources_url()}/source-1/content"
    )

    assert response.status_code == 200
    assert response.json()["content_available"] is True
    assert response.json()["summary"] == "Research summary."
    assert response.json()["extracted_content"] == (
        "Full extracted source content."
    )


def test_task_ownership_is_checked(api_client):
    api_client.client.get(sources_url())

    api_client.task_service.get_task.assert_called_once_with(
        task_id=TASK_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


@pytest.mark.parametrize(
    "endpoint",
    [
        "",
        "/source-1",
        "/source-1/findings",
        "/source-1/content",
    ],
)
def test_incomplete_task_blocks_all_endpoints(
    api_client,
    endpoint,
):
    api_client.task_service.get_task.return_value = (
        SimpleNamespace(
            id=TASK_ID,
            status="running",
        )
    )

    response = api_client.client.get(
        f"{sources_url()}{endpoint}"
    )

    assert response.status_code == 409
    assert "completed" in response.json()["detail"].lower()


def test_missing_source_returns_404(api_client):
    api_client.source_service.get_source.side_effect = (
        LookupError("Source not found.")
    )

    response = api_client.client.get(
        f"{sources_url()}/missing-source"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Source not found."


def test_missing_source_findings_returns_404(api_client):
    api_client.source_service.get_source_findings.side_effect = (
        LookupError("Source not found.")
    )

    response = api_client.client.get(
        f"{sources_url()}/missing-source/findings"
    )

    assert response.status_code == 404


def test_missing_source_content_returns_404(api_client):
    api_client.source_service.get_source_content.side_effect = (
        LookupError("Source not found.")
    )

    response = api_client.client.get(
        f"{sources_url()}/missing-source/content"
    )

    assert response.status_code == 404


def test_missing_research_result_returns_404(api_client):
    api_client.source_service.list_sources.side_effect = (
        LookupError("Research result not found.")
    )

    response = api_client.client.get(sources_url())

    assert response.status_code == 404


def test_invalid_research_result_returns_422(api_client):
    api_client.source_service.list_sources.side_effect = (
        ValueError("Invalid research result payload.")
    )

    response = api_client.client.get(sources_url())

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"min_credibility": -0.1},
        {"min_credibility": 1.1},
        {"min_relevance": -0.1},
        {"min_relevance": 1.1},
        {"offset": -1},
        {"limit": 0},
        {"limit": 101},
    ],
)
def test_invalid_list_query_parameters_return_422(
    api_client,
    params,
):
    response = api_client.client.get(
        sources_url(),
        params=params,
    )

    assert response.status_code == 422


def test_database_session_is_passed_to_services(api_client):
    api_client.client.get(sources_url())

    api_client.task_service.get_task.assert_called_once()
    api_client.source_service.list_sources.assert_called_once()


def test_source_detail_receives_correct_identifiers(api_client):
    api_client.client.get(
        f"{sources_url()}/source-1"
    )

    api_client.source_service.get_source.assert_called_once_with(
        task_id=TASK_ID,
        source_id="source-1",
    )


def test_source_findings_receives_correct_identifiers(api_client):
    api_client.client.get(
        f"{sources_url()}/source-1/findings"
    )

    api_client.source_service.get_source_findings.assert_called_once_with(
        task_id=TASK_ID,
        source_id="source-1",
    )


def test_source_content_receives_correct_identifiers(api_client):
    api_client.client.get(
        f"{sources_url()}/source-1/content"
    )

    api_client.source_service.get_source_content.assert_called_once_with(
        task_id=TASK_ID,
        source_id="source-1",
    )
