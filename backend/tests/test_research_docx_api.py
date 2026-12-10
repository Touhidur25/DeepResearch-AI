
import asyncio
import uuid
from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from docx import Document
from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

import app.api.v1.routes.research_documents as route_module

from app.services.research_document_service import (
    DOCX_MIME_TYPE,
    ResearchDocumentDuplicateError,
    ResearchDocumentValidationError,
    ResearchProjectNotFoundError,
)


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
DOCUMENT_ID = uuid.uuid4()
NOW = datetime.now(timezone.utc)

CURRENT_USER = SimpleNamespace(id=USER_ID)

DOCUMENT = SimpleNamespace(
    id=DOCUMENT_ID,
    project_id=PROJECT_ID,
    original_filename="research.docx",
    mime_type=DOCX_MIME_TYPE,
    file_size=500,
    page_count=0,
    sha256="b" * 64,
    extracted_text="DOCX research document text.",
    created_at=NOW,
    updated_at=NOW,
)


def create_docx() -> bytes:
    document = Document()
    document.add_heading("DOCX API Test", level=1)
    document.add_paragraph("DOCX upload API test content.")

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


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


def make_docx_upload(
    content=None,
    filename="research.docx",
    content_type=DOCX_MIME_TYPE,
):
    if content is None:
        content = create_docx()

    return UploadFile(
        file=BytesIO(content),
        filename=filename,
        headers=Headers(
            {"content-type": content_type}
        ),
    )


def test_upload_docx_returns_created_document(api_services):
    db, document_service = api_services
    content = create_docx()

    document_service.upload_document.return_value = DOCUMENT

    response = asyncio.run(
        route_module.upload_research_document(
            project_id=PROJECT_ID,
            file=make_docx_upload(content=content),
            current_user=CURRENT_USER,
            db=db,
        )
    )

    assert response is DOCUMENT

    document_service.upload_document.assert_called_once_with(
        project_id=PROJECT_ID,
        user_id=USER_ID,
        filename="research.docx",
        content_type=DOCX_MIME_TYPE,
        content=content,
    )


def test_upload_docx_accepts_octet_stream(api_services):
    db, document_service = api_services
    content = create_docx()

    document_service.upload_document.return_value = DOCUMENT

    response = asyncio.run(
        route_module.upload_research_document(
            project_id=PROJECT_ID,
            file=make_docx_upload(
                content=content,
                content_type="application/octet-stream",
            ),
            current_user=CURRENT_USER,
            db=db,
        )
    )

    assert response is DOCUMENT

    document_service.upload_document.assert_called_once_with(
        project_id=PROJECT_ID,
        user_id=USER_ID,
        filename="research.docx",
        content_type="application/octet-stream",
        content=content,
    )


def test_upload_docx_returns_404_for_missing_project(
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
                make_docx_upload(),
                CURRENT_USER,
                db,
            )
        )

    assert exc_info.value.status_code == 404


def test_upload_docx_returns_409_for_duplicate(
    api_services,
):
    db, document_service = api_services

    document_service.upload_document.side_effect = (
        ResearchDocumentDuplicateError(
            "This document has already been uploaded."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            route_module.upload_research_document(
                PROJECT_ID,
                make_docx_upload(),
                CURRENT_USER,
                db,
            )
        )

    assert exc_info.value.status_code == 409


def test_upload_docx_returns_400_for_invalid_document(
    api_services,
):
    db, document_service = api_services

    document_service.upload_document.side_effect = (
        ResearchDocumentValidationError(
            "The uploaded file is not a valid DOCX document."
        )
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            route_module.upload_research_document(
                PROJECT_ID,
                make_docx_upload(),
                CURRENT_USER,
                db,
            )
        )

    assert exc_info.value.status_code == 400


def test_upload_docx_closes_uploaded_file(api_services):
    db, document_service = api_services

    document_service.upload_document.return_value = DOCUMENT
    upload = make_docx_upload()

    asyncio.run(
        route_module.upload_research_document(
            PROJECT_ID,
            upload,
            CURRENT_USER,
            db,
        )
    )

    assert upload.file.closed


def test_upload_docx_closes_file_after_validation_error(
    api_services,
):
    db, document_service = api_services

    document_service.upload_document.side_effect = (
        ResearchDocumentValidationError(
            "Invalid DOCX document."
        )
    )

    upload = make_docx_upload()

    with pytest.raises(HTTPException):
        asyncio.run(
            route_module.upload_research_document(
                PROJECT_ID,
                upload,
                CURRENT_USER,
                db,
            )
        )

    assert upload.file.closed

