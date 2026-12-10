
import asyncio
import uuid
from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

import app.api.v1.routes.research_documents as route_module

from app.services.research_document_service import (
    ResearchDocumentDuplicateError,
    ResearchDocumentNotFoundError,
    ResearchDocumentValidationError,
    ResearchProjectNotFoundError,
)


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
DOCUMENT_ID = uuid.uuid4()

CURRENT_USER = SimpleNamespace(id=USER_ID)
NOW = datetime.now(timezone.utc)

DOCUMENT = SimpleNamespace(
    id=DOCUMENT_ID,
    project_id=PROJECT_ID,
    original_filename="research.pdf",
    mime_type="application/pdf",
    file_size=100,
    page_count=2,
    sha256="a" * 64,
    extracted_text="Research document text.",
    created_at=NOW,
    updated_at=NOW,
)


@pytest.fixture
def api_services(monkeypatch):
    db = MagicMock()
    document_service = MagicMock()

    class FakeResearchDocumentService:
        def __init__(self, session):
            assert session is db

        def __getattr__(self, name):
            return getattr(document_service, name)

    monkeypatch.setattr(
        route_module,
        "ResearchDocumentService",
        FakeResearchDocumentService,
    )

    return db, document_service


def make_upload_file(
    content=b"%PDF-test-content",
    filename="research.pdf",
    content_type="application/pdf",
):
    return UploadFile(
        file=BytesIO(content),
        filename=filename,
        headers=Headers(
            {"content-type": content_type}
        ),
    )


def test_upload_document_returns_created_document(api_services):
    db, document_service = api_services

    document_service.upload_document.return_value = DOCUMENT

    response = asyncio.run(
        route_module.upload_research_document(
            project_id=PROJECT_ID,
            file=make_upload_file(),
            current_user=CURRENT_USER,
            db=db,
        )
    )

    assert response is DOCUMENT

    document_service.upload_document.assert_called_once_with(
        project_id=PROJECT_ID,
        user_id=USER_ID,
        filename="research.pdf",
        content_type="application/pdf",
        content=b"%PDF-test-content",
    )


def test_upload_document_returns_404_for_missing_project(
    api_services,
):
    db, document_service = api_services

    document_service.upload_document.side_effect = (
        ResearchProjectNotFoundError(
            "Research project not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            route_module.upload_research_document(
                PROJECT_ID,
                make_upload_file(),
                CURRENT_USER,
                db,
            )
        )

    assert exc_info.value.status_code == 404


def test_upload_document_returns_409_for_duplicate(
    api_services,
):
    db, document_service = api_services

    document_service.upload_document.side_effect = (
        ResearchDocumentDuplicateError(
            "This PDF has already been uploaded."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            route_module.upload_research_document(
                PROJECT_ID,
                make_upload_file(),
                CURRENT_USER,
                db,
            )
        )

    assert exc_info.value.status_code == 409


def test_upload_document_returns_400_for_invalid_pdf(
    api_services,
):
    db, document_service = api_services

    document_service.upload_document.side_effect = (
        ResearchDocumentValidationError(
            "The uploaded file is not a valid PDF."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            route_module.upload_research_document(
                PROJECT_ID,
                make_upload_file(),
                CURRENT_USER,
                db,
            )
        )

    assert exc_info.value.status_code == 400


def test_upload_document_closes_uploaded_file(api_services):
    db, document_service = api_services

    document_service.upload_document.return_value = DOCUMENT
    upload = make_upload_file()

    asyncio.run(
        route_module.upload_research_document(
            PROJECT_ID,
            upload,
            CURRENT_USER,
            db,
        )
    )

    assert upload.file.closed


def test_list_documents_returns_paginated_response(api_services):
    db, document_service = api_services

    documents = [DOCUMENT]

    document_service.list_documents.return_value = (
        documents,
        1,
    )

    response = route_module.list_research_documents(
        project_id=PROJECT_ID,
        offset=5,
        limit=10,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.total == 1
    assert len(response.items) == 1
    assert response.items[0].id == DOCUMENT_ID
    assert response.offset == 5
    assert response.limit == 10

    document_service.list_documents.assert_called_once_with(
        project_id=PROJECT_ID,
        user_id=USER_ID,
        offset=5,
        limit=10,
    )


def test_list_documents_returns_404_for_missing_project(
    api_services,
):
    db, document_service = api_services

    document_service.list_documents.side_effect = (
        ResearchProjectNotFoundError(
            "Research project not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.list_research_documents(
            PROJECT_ID,
            0,
            20,
            CURRENT_USER,
            db,
        )

    assert exc_info.value.status_code == 404


def test_get_document_returns_detail(api_services):
    db, document_service = api_services

    document_service.get_document.return_value = DOCUMENT

    response = route_module.get_research_document(
        project_id=PROJECT_ID,
        document_id=DOCUMENT_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response is DOCUMENT

    document_service.get_document.assert_called_once_with(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


def test_get_document_returns_404_when_missing(api_services):
    db, document_service = api_services

    document_service.get_document.side_effect = (
        ResearchDocumentNotFoundError(
            "Research document not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.get_research_document(
            PROJECT_ID,
            DOCUMENT_ID,
            CURRENT_USER,
            db,
        )

    assert exc_info.value.status_code == 404


def test_delete_document_returns_success(api_services):
    db, document_service = api_services

    response = route_module.delete_research_document(
        project_id=PROJECT_ID,
        document_id=DOCUMENT_ID,
        current_user=CURRENT_USER,
        db=db,
    )

    assert response.document_id == DOCUMENT_ID
    assert "successfully" in response.message

    document_service.delete_document.assert_called_once_with(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


def test_delete_document_returns_404_when_missing(api_services):
    db, document_service = api_services

    document_service.delete_document.side_effect = (
        ResearchDocumentNotFoundError(
            "Research document not found."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        route_module.delete_research_document(
            PROJECT_ID,
            DOCUMENT_ID,
            CURRENT_USER,
            db,
        )

    assert exc_info.value.status_code == 404
