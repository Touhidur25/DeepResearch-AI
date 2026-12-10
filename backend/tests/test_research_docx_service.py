
import uuid
import zipfile
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from docx import Document

import app.services.research_document_service as service_module
from app.services.research_document_service import (
    DOCX_MIME_TYPE,
    ResearchDocumentDuplicateError,
    ResearchDocumentService,
    ResearchDocumentValidationError,
    ResearchProjectNotFoundError,
)


def create_docx() -> bytes:
    document = Document()

    document.add_heading("DeepResearch AI DOCX Test", level=1)
    document.add_paragraph(
        "This is a DOCX paragraph for extraction testing."
    )

    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Feature"
    table.cell(0, 1).text = "Status"
    table.cell(1, 0).text = "DOCX Upload"
    table.cell(1, 1).text = "Working"

    section = document.sections[0]
    section.header.paragraphs[0].text = "DOCX Test Header"
    section.footer.paragraphs[0].text = "DOCX Test Footer"

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


@pytest.fixture
def docx_service(monkeypatch, tmp_path):
    repository = MagicMock()
    project = SimpleNamespace(id=uuid.uuid4())

    repository.get_owned_project.return_value = project
    repository.get_by_hash.return_value = None
    repository.create.side_effect = lambda document: document

    monkeypatch.setattr(
        service_module,
        "ResearchDocumentRepository",
        lambda db: repository,
    )

    monkeypatch.setattr(
        service_module,
        "STORAGE_ROOT",
        tmp_path,
    )

    db = MagicMock()
    service = ResearchDocumentService(db)

    return service, repository, db, project, tmp_path


def test_validate_valid_docx():
    content = create_docx()

    ResearchDocumentService._validate_docx_content(content)


def test_extract_docx_paragraphs_and_tables():
    content = create_docx()

    extracted = ResearchDocumentService._extract_docx_text(content)

    assert "DeepResearch AI DOCX Test" in extracted
    assert (
        "This is a DOCX paragraph for extraction testing."
        in extracted
    )
    assert "Feature | Status" in extracted
    assert "DOCX Upload | Working" in extracted


def test_extract_docx_header_and_footer():
    content = create_docx()

    extracted = ResearchDocumentService._extract_docx_text(content)

    assert "DOCX Test Header" in extracted
    assert "DOCX Test Footer" in extracted


def test_reject_empty_docx():
    with pytest.raises(
        ResearchDocumentValidationError,
        match="empty",
    ):
        ResearchDocumentService._validate_docx_content(b"")


def test_reject_non_zip_docx():
    with pytest.raises(
        ResearchDocumentValidationError,
        match="valid DOCX",
    ):
        ResearchDocumentService._validate_docx_content(
            b"This is not a DOCX archive."
        )


def test_reject_zip_without_docx_structure():
    buffer = BytesIO()

    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("example.txt", "not a docx")

    with pytest.raises(
        ResearchDocumentValidationError,
        match="valid DOCX",
    ):
        ResearchDocumentService._validate_docx_content(
            buffer.getvalue()
        )


def test_reject_oversized_docx(monkeypatch):
    monkeypatch.setattr(
        service_module,
        "MAX_DOCUMENT_SIZE",
        10,
    )

    with pytest.raises(
        ResearchDocumentValidationError,
        match="20 MB",
    ):
        ResearchDocumentService._validate_docx_content(
            b"x" * 11
        )


def test_upload_docx_success(docx_service):
    service, repository, _, project, storage_root = docx_service

    user_id = uuid.uuid4()
    content = create_docx()

    uploaded = service.upload_document(
        project_id=project.id,
        user_id=user_id,
        filename="research.docx",
        content_type=DOCX_MIME_TYPE,
        content=content,
    )

    assert uploaded.project_id == project.id
    assert uploaded.original_filename == "research.docx"
    assert uploaded.mime_type == DOCX_MIME_TYPE
    assert uploaded.file_size == len(content)
    assert uploaded.page_count == 0
    assert uploaded.sha256
    assert "DeepResearch AI DOCX Test" in uploaded.extracted_text
    assert "DOCX Upload | Working" in uploaded.extracted_text

    stored_file = storage_root / uploaded.storage_key

    assert stored_file.is_file()
    assert stored_file.read_bytes() == content

    repository.create.assert_called_once()


def test_upload_docx_with_octet_stream(docx_service):
    service, repository, _, project, _ = docx_service

    uploaded = service.upload_document(
        project_id=project.id,
        user_id=uuid.uuid4(),
        filename="research.docx",
        content_type="application/octet-stream",
        content=create_docx(),
    )

    assert uploaded.mime_type == DOCX_MIME_TYPE
    repository.create.assert_called_once()


def test_reject_duplicate_docx(docx_service):
    service, repository, _, project, _ = docx_service

    repository.get_by_hash.return_value = SimpleNamespace(
        id=uuid.uuid4(),
    )

    with pytest.raises(
        ResearchDocumentDuplicateError,
        match="already been uploaded",
    ):
        service.upload_document(
            project_id=project.id,
            user_id=uuid.uuid4(),
            filename="duplicate.docx",
            content_type=DOCX_MIME_TYPE,
            content=create_docx(),
        )

    repository.create.assert_not_called()


def test_reject_wrong_docx_mime_type(docx_service):
    service, repository, _, project, _ = docx_service

    with pytest.raises(
        ResearchDocumentValidationError,
        match="Invalid content type",
    ):
        service.upload_document(
            project_id=project.id,
            user_id=uuid.uuid4(),
            filename="research.docx",
            content_type="application/pdf",
            content=create_docx(),
        )

    repository.create.assert_not_called()


def test_reject_docx_with_pdf_extension(docx_service):
    service, repository, _, project, _ = docx_service

    with pytest.raises(
        ResearchDocumentValidationError,
        match="valid PDF",
    ):
        service.upload_document(
            project_id=project.id,
            user_id=uuid.uuid4(),
            filename="research.pdf",
            content_type="application/pdf",
            content=create_docx(),
        )

    repository.create.assert_not_called()


def test_reject_unsupported_extension(docx_service):
    service, repository, _, project, _ = docx_service

    with pytest.raises(
        ResearchDocumentValidationError,
        match="Only PDF and DOCX",
    ):
        service.upload_document(
            project_id=project.id,
            user_id=uuid.uuid4(),
            filename="research.txt",
            content_type="text/plain",
            content=b"some text",
        )

    repository.create.assert_not_called()


def test_reject_docx_for_unowned_project(docx_service):
    service, repository, _, project, _ = docx_service

    repository.get_owned_project.return_value = None

    with pytest.raises(ResearchProjectNotFoundError):
        service.upload_document(
            project_id=project.id,
            user_id=uuid.uuid4(),
            filename="research.docx",
            content_type=DOCX_MIME_TYPE,
            content=create_docx(),
        )

    repository.create.assert_not_called()


def test_reject_corrupted_docx_during_extraction():
    with pytest.raises(
        ResearchDocumentValidationError,
        match="corrupted",
    ):
        ResearchDocumentService._extract_docx_text(
            b"not-a-real-docx"
        )


def test_docx_storage_uses_docx_extension(docx_service):
    service, _, _, project, storage_root = docx_service

    uploaded = service.upload_document(
        project_id=project.id,
        user_id=uuid.uuid4(),
        filename="research.docx",
        content_type=DOCX_MIME_TYPE,
        content=create_docx(),
    )

    assert Path(uploaded.stored_filename).suffix == ".docx"
    assert (storage_root / uploaded.storage_key).is_file()
