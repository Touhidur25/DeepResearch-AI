import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.api.v1.routes.research_documents as route_module
from app.schemas.document_analysis import (
    DocumentAnalysisRequest,
    DocumentAnalysisResponse,
    DocumentAnalysisContent,
)
from app.services.research_document_analysis_service import (
    ResearchDocumentAnalysisNotFoundError,
    ResearchDocumentAnalysisValidationError,
)


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
DOCUMENT_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)

NOW = datetime.now(timezone.utc)

RESPONSE = DocumentAnalysisResponse(
    document_id=DOCUMENT_ID,
    project_id=PROJECT_ID,
    filename="paper.pdf",
    content_sha256="a" * 64,
    analysis_version=1,
    model_name="test-model",
    analyzed_at=NOW,
    result=DocumentAnalysisContent(
        document_type="research paper",
        executive_summary="A concise summary.",
    ),
)


@pytest.fixture
def api_services(monkeypatch):
    db = MagicMock()
    service = MagicMock()

    class FakeAnalysisService:
        def __init__(self, session):
            assert session is db

        def __getattr__(self, name):
            return getattr(service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchDocumentAnalysisService",
        FakeAnalysisService,
    )

    return db, service


def test_analyze_document_returns_analysis(api_services):
    db, service = api_services

    service.analyze_document.return_value = RESPONSE

    response = route_module.analyze_research_document(
        project_id=PROJECT_ID,
        document_id=DOCUMENT_ID,
        request=DocumentAnalysisRequest(
            force_refresh=True
        ),
        current_user=CURRENT_USER,
        db=db,
    )

    assert response is RESPONSE

    service.analyze_document.assert_called_once_with(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
        force_refresh=True,
    )


def test_analyze_document_returns_404_for_missing_document(
    api_services,
):
    db, service = api_services

    service.analyze_document.side_effect = (
        ResearchDocumentAnalysisNotFoundError(
            "Research document not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.analyze_research_document(
            PROJECT_ID,
            DOCUMENT_ID,
            DocumentAnalysisRequest(),
            CURRENT_USER,
            db,
        )

    assert exc_info.value.status_code == 404


def test_analyze_document_returns_422_for_empty_extracted_text(
    api_services,
):
    db, service = api_services

    service.analyze_document.side_effect = (
        ResearchDocumentAnalysisValidationError(
            "No extractable text was found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.analyze_research_document(
            PROJECT_ID,
            DOCUMENT_ID,
            DocumentAnalysisRequest(),
            CURRENT_USER,
            db,
        )

    assert exc_info.value.status_code == 422


def test_analyze_document_returns_503_when_llm_is_not_configured(
    api_services,
):
    db, service = api_services

    service.analyze_document.side_effect = RuntimeError(
        "GROQ_API_KEY is not configured."
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.analyze_research_document(
            PROJECT_ID,
            DOCUMENT_ID,
            DocumentAnalysisRequest(),
            CURRENT_USER,
            db,
        )

    assert exc_info.value.status_code == 503


def test_get_document_analysis_returns_saved_result(api_services):
    db, service = api_services

    service.get_analysis.return_value = RESPONSE

    response = route_module.get_research_document_analysis(
        PROJECT_ID,
        DOCUMENT_ID,
        CURRENT_USER,
        db,
    )

    assert response is RESPONSE

    service.get_analysis.assert_called_once_with(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


def test_get_document_analysis_status_returns_status(
    api_services,
):
    db, service = api_services

    expected = {
        "document_id": DOCUMENT_ID,
        "analyzed": True,
        "analyzed_at": NOW,
        "analysis_version": 1,
    }

    service.get_analysis_status.return_value = expected

    response = route_module.get_research_document_analysis_status(
        PROJECT_ID,
        DOCUMENT_ID,
        CURRENT_USER,
        db,
    )

    assert response == expected