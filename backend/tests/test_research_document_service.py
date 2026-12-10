
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pymupdf
import pytest

import app.services.research_document_service as service_module
from app.services.research_document_service import (
    ResearchDocumentDuplicateError,
    ResearchDocumentNotFoundError,
    ResearchDocumentService,
    ResearchDocumentValidationError,
    ResearchProjectNotFoundError,
)


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
DOCUMENT_ID = uuid.uuid4()

PROJECT = SimpleNamespace(
    id=PROJECT_ID,
    user_id=USER_ID,
    title="AI Research Project",
)


def create_pdf(text="Artificial Intelligence Research"):
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


@pytest.fixture
def document_service(monkeypatch, tmp_path):
    repository = MagicMock()

    class FakeResearchDocumentRepository:
        def __init__(self, db):
            self.db = db

        def __getattr__(self, name):
            return getattr(repository, name)

    monkeypatch.setattr(
        service_module,
        "ResearchDocumentRepository",
        FakeResearchDocumentRepository,
    )

    monkeypatch.setattr(
        service_module,
        "STORAGE_ROOT",
        tmp_path / "research_documents",
    )

    repository.get_owned_project.return_value = PROJECT
    repository.get_by_hash.return_value = None

    service = ResearchDocumentService(MagicMock())

    return service, repository, tmp_path / "research_documents"


def test_upload_document_saves_pdf_and_extracts_text(
    document_service,
):
    service, repository, storage_root = document_service

    content = create_pdf("Artificial Intelligence improves research.")
    repository.create.side_effect = lambda document: document

    document = service.upload_document(
        project_id=PROJECT_ID,
        user_id=USER_ID,
        filename="research.pdf",
        content_type="application/pdf",
        content=content,
    )

    assert document.project_id == PROJECT_ID
    assert document.original_filename == "research.pdf"
    assert document.mime_type == "application/pdf"
    assert document.file_size == len(content)
    assert document.page_count == 1
    assert len(document.sha256) == 64
    assert "Artificial Intelligence" in document.extracted_text

    stored_file = storage_root / document.storage_key

    assert stored_file.exists()
    assert stored_file.read_bytes() == content

    repository.create.assert_called_once()


def test_upload_document_rejects_duplicate(document_service):
    service, repository, storage_root = document_service

    content = create_pdf()

    repository.get_by_hash.return_value = SimpleNamespace(
        id=DOCUMENT_ID,
    )

    with pytest.raises(
        ResearchDocumentDuplicateError,
        match="already been uploaded",
    ):
        service.upload_document(
            PROJECT_ID,
            USER_ID,
            "research.pdf",
            "application/pdf",
            content,
        )

    repository.create.assert_not_called()
    assert not storage_root.exists()


def test_upload_document_rejects_unowned_project(
    document_service,
):
    service, repository, storage_root = document_service

    repository.get_owned_project.return_value = None

    with pytest.raises(ResearchProjectNotFoundError):
        service.upload_document(
            PROJECT_ID,
            USER_ID,
            "research.pdf",
            "application/pdf",
            create_pdf(),
        )

    repository.get_by_hash.assert_not_called()
    repository.create.assert_not_called()
    assert not storage_root.exists()


@pytest.mark.parametrize(
    "filename",
    [
        None,
        "",
        "research.txt",
        "folder/research.txt",
    ],
)
def test_upload_document_rejects_invalid_filename(
    document_service,
    filename,
):
    service, repository, _ = document_service

    with pytest.raises(ResearchDocumentValidationError):
        service.upload_document(
            PROJECT_ID,
            USER_ID,
            filename,
            "application/pdf",
            create_pdf(),
        )

    repository.create.assert_not_called()


def test_upload_document_rejects_invalid_content_type(
    document_service,
):
    service, repository, _ = document_service

    with pytest.raises(
        ResearchDocumentValidationError,
        match="Invalid content type",
    ):
        service.upload_document(
            PROJECT_ID,
            USER_ID,
            "research.pdf",
            "text/plain",
            create_pdf(),
        )

    repository.create.assert_not_called()


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"This is not a PDF file.",
        b"%PDF-this is a corrupted PDF",
    ],
)
def test_upload_document_rejects_invalid_pdf(
    document_service,
    content,
):
    service, repository, _ = document_service

    with pytest.raises(ResearchDocumentValidationError):
        service.upload_document(
            PROJECT_ID,
            USER_ID,
            "research.pdf",
            "application/pdf",
            content,
        )

    repository.create.assert_not_called()


def test_upload_document_rejects_oversized_pdf(
    document_service,
    monkeypatch,
):
    service, repository, _ = document_service

    monkeypatch.setattr(
        service_module,
        "MAX_PDF_SIZE",
        10,
    )

    content = b"%PDF-" + b"x" * 20

    with pytest.raises(
        ResearchDocumentValidationError,
        match="20 MB",
    ):
        service.upload_document(
            PROJECT_ID,
            USER_ID,
            "research.pdf",
            "application/pdf",
            content,
        )

    repository.create.assert_not_called()


def test_upload_document_rejects_password_protected_pdf(
    document_service,
):
    service, _, _ = document_service

    with pytest.raises(ResearchDocumentValidationError):
        service._extract_pdf_text(b"%PDF-invalid-encrypted-file")


def test_list_documents_returns_repository_result(
    document_service,
):
    service, repository, _ = document_service

    expected_documents = [
        SimpleNamespace(id=DOCUMENT_ID),
    ]

    repository.list_by_project.return_value = (
        expected_documents,
        1,
    )

    documents, total = service.list_documents(
        project_id=PROJECT_ID,
        user_id=USER_ID,
        offset=5,
        limit=10,
    )

    assert documents == expected_documents
    assert total == 1

    repository.list_by_project.assert_called_once_with(
        project_id=PROJECT_ID,
        user_id=USER_ID,
        offset=5,
        limit=10,
    )


def test_list_documents_rejects_unowned_project(
    document_service,
):
    service, repository, _ = document_service

    repository.get_owned_project.return_value = None

    with pytest.raises(ResearchProjectNotFoundError):
        service.list_documents(
            project_id=PROJECT_ID,
            user_id=USER_ID,
        )

    repository.list_by_project.assert_not_called()


def test_get_document_returns_document(document_service):
    service, repository, _ = document_service

    expected_document = SimpleNamespace(id=DOCUMENT_ID)
    repository.get_by_id.return_value = expected_document

    result = service.get_document(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    assert result is expected_document

    repository.get_by_id.assert_called_once_with(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


def test_get_document_raises_when_not_found(document_service):
    service, repository, _ = document_service

    repository.get_by_id.return_value = None

    with pytest.raises(
        ResearchDocumentNotFoundError,
        match="not found",
    ):
        service.get_document(
            DOCUMENT_ID,
            PROJECT_ID,
            USER_ID,
        )


def test_delete_document_removes_database_record_and_file(
    document_service,
):
    service, repository, storage_root = document_service

    storage_key = f"{PROJECT_ID}/{DOCUMENT_ID}.pdf"
    destination = storage_root / storage_key

    destination.parent.mkdir(parents=True)
    destination.write_bytes(create_pdf())

    document = SimpleNamespace(
        id=DOCUMENT_ID,
        storage_key=storage_key,
    )

    repository.get_by_id.return_value = document

    service.delete_document(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    repository.delete.assert_called_once_with(document)

    assert not destination.exists()
    assert not destination.parent.exists()


def test_delete_document_does_not_remove_file_when_not_found(
    document_service,
):
    service, repository, _ = document_service

    repository.get_by_id.return_value = None

    with pytest.raises(ResearchDocumentNotFoundError):
        service.delete_document(
            DOCUMENT_ID,
            PROJECT_ID,
            USER_ID,
        )

    repository.delete.assert_not_called()
