
import hashlib
import re
import uuid
import zipfile
from io import BytesIO
from pathlib import Path

import pymupdf
from docx import Document as WordDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.models.research_document import ResearchDocument
from app.repositories.research_document_repository import (
    ResearchDocumentRepository,
)


MAX_DOCUMENT_SIZE = 20 * 1024 * 1024
MAX_PDF_SIZE = MAX_DOCUMENT_SIZE
MAX_PDF_PAGES = 500
MAX_FILENAME_LENGTH = 255
MAX_DOCX_UNCOMPRESSED_SIZE = 100 * 1024 * 1024
MAX_DOCX_ENTRIES = 10000

PDF_MIME_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
}

DOCX_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)

DOCX_MIME_TYPES = {
    DOCX_MIME_TYPE,
    "application/octet-stream",
}

STORAGE_ROOT = (
    PROJECT_ROOT / "data" / "uploads" / "research_documents"
)


class ResearchProjectNotFoundError(Exception):
    """Raised when a project does not exist or belong to the user."""


class ResearchDocumentNotFoundError(Exception):
    """Raised when a document cannot be found."""


class ResearchDocumentDuplicateError(Exception):
    """Raised when the same document already exists in a project."""


class ResearchDocumentValidationError(ValueError):
    """Raised when an uploaded document is invalid."""


class ResearchDocumentService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = ResearchDocumentRepository(db)

    @staticmethod
    def _validate_filename(filename: str | None) -> str:
        if not filename:
            raise ResearchDocumentValidationError(
                "A document filename is required."
            )

        filename = filename.replace("\\", "/").split("/")[-1].strip()
        filename = re.sub(r"[\x00-\x1f\x7f]", "", filename)

        if not filename:
            raise ResearchDocumentValidationError(
                "The filename is invalid."
            )

        if len(filename) > MAX_FILENAME_LENGTH:
            raise ResearchDocumentValidationError(
                "Filename cannot exceed 255 characters."
            )

        if Path(filename).suffix.lower() not in {".pdf", ".docx"}:
            raise ResearchDocumentValidationError(
                "Only PDF and DOCX files are supported."
            )

        return filename

    @staticmethod
    def _validate_pdf_content(content: bytes) -> None:
        if not content:
            raise ResearchDocumentValidationError(
                "The uploaded PDF is empty."
            )

        if len(content) > MAX_PDF_SIZE:
            raise ResearchDocumentValidationError(
                "PDF file size cannot exceed 20 MB."
            )

        if b"%PDF-" not in content[:1024]:
            raise ResearchDocumentValidationError(
                "The uploaded file is not a valid PDF."
            )

    @staticmethod
    def _validate_docx_content(content: bytes) -> None:
        if not content:
            raise ResearchDocumentValidationError(
                "The uploaded DOCX is empty."
            )

        if len(content) > MAX_DOCUMENT_SIZE:
            raise ResearchDocumentValidationError(
                "DOCX file size cannot exceed 20 MB."
            )

        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                entries = archive.infolist()
                names = {entry.filename for entry in entries}

                if len(entries) > MAX_DOCX_ENTRIES:
                    raise ResearchDocumentValidationError(
                        "The DOCX contains too many archive entries."
                    )

                if (
                    "[Content_Types].xml" not in names
                    or "word/document.xml" not in names
                ):
                    raise ResearchDocumentValidationError(
                        "The uploaded file is not a valid DOCX document."
                    )

                total_uncompressed_size = sum(
                    entry.file_size for entry in entries
                )

                if (
                    total_uncompressed_size
                    > MAX_DOCX_UNCOMPRESSED_SIZE
                ):
                    raise ResearchDocumentValidationError(
                        "The DOCX expands beyond the allowed size."
                    )

                if archive.testzip() is not None:
                    raise ResearchDocumentValidationError(
                        "The DOCX archive is corrupted."
                    )

        except ResearchDocumentValidationError:
            raise

        except (zipfile.BadZipFile, OSError, ValueError) as exc:
            raise ResearchDocumentValidationError(
                "The uploaded file is not a valid DOCX document."
            ) from exc

    @staticmethod
    def _extract_pdf_text(
        content: bytes,
    ) -> tuple[int, str]:
        try:
            with pymupdf.open(
                stream=content,
                filetype="pdf",
            ) as document:
                if document.needs_pass:
                    raise ResearchDocumentValidationError(
                        "Password-protected PDFs are not supported."
                    )

                page_count = document.page_count

                if page_count == 0:
                    raise ResearchDocumentValidationError(
                        "The PDF does not contain any pages."
                    )

                if page_count > MAX_PDF_PAGES:
                    raise ResearchDocumentValidationError(
                        "PDF cannot contain more than 500 pages."
                    )

                extracted_parts: list[str] = []

                for page in document:
                    page_text = page.get_text("text")

                    if page_text.strip():
                        extracted_parts.append(page_text.strip())

                return page_count, "\n\n".join(extracted_parts)

        except ResearchDocumentValidationError:
            raise

        except Exception as exc:
            raise ResearchDocumentValidationError(
                "The PDF is corrupted or could not be processed."
            ) from exc

    @staticmethod
    def _extract_docx_text(content: bytes) -> str:
        try:
            document = WordDocument(BytesIO(content))
            extracted_parts: list[str] = []

            # Preserve paragraph and table order from the document body.
            for element in document.element.body.iterchildren():
                if element.tag.endswith("}p"):
                    paragraph = Paragraph(element, document)

                    if paragraph.text.strip():
                        extracted_parts.append(paragraph.text.strip())

                elif element.tag.endswith("}tbl"):
                    table = Table(element, document)

                    for row in table.rows:
                        cells = [
                            cell.text.strip()
                            for cell in row.cells
                            if cell.text.strip()
                        ]

                        if cells:
                            extracted_parts.append(" | ".join(cells))

            # Include section headers and footers.
            for section in document.sections:
                for paragraph in section.header.paragraphs:
                    if paragraph.text.strip():
                        extracted_parts.append(
                            paragraph.text.strip()
                        )

                for paragraph in section.footer.paragraphs:
                    if paragraph.text.strip():
                        extracted_parts.append(
                            paragraph.text.strip()
                        )

            return "\n\n".join(extracted_parts)

        except Exception as exc:
            raise ResearchDocumentValidationError(
                "The DOCX is corrupted or could not be processed."
            ) from exc

    def upload_document(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> ResearchDocument:
        project = self.repository.get_owned_project(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ResearchProjectNotFoundError(
                "Research project not found."
            )

        original_filename = self._validate_filename(filename)
        extension = Path(original_filename).suffix.lower()

        if extension == ".pdf":
            if content_type not in PDF_MIME_TYPES:
                raise ResearchDocumentValidationError(
                    "Invalid content type. Expected a PDF file."
                )

            self._validate_pdf_content(content)
            page_count, extracted_text = self._extract_pdf_text(content)
            mime_type = "application/pdf"

        elif extension == ".docx":
            if content_type not in DOCX_MIME_TYPES:
                raise ResearchDocumentValidationError(
                    "Invalid content type. Expected a DOCX file."
                )

            self._validate_docx_content(content)
            extracted_text = self._extract_docx_text(content)
            page_count = 0
            mime_type = DOCX_MIME_TYPE

        else:
            raise ResearchDocumentValidationError(
                "Only PDF and DOCX files are supported."
            )

        sha256 = hashlib.sha256(content).hexdigest()

        existing_document = self.repository.get_by_hash(
            project_id=project_id,
            sha256=sha256,
        )

        if existing_document is not None:
            raise ResearchDocumentDuplicateError(
                "This document has already been uploaded to this project."
            )

        document_id = uuid.uuid4()
        stored_filename = f"{document_id}{extension}"
        storage_key = f"{project_id}/{stored_filename}"
        destination = STORAGE_ROOT / storage_key

        try:
            destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with destination.open("xb") as file:
                file.write(content)

            document = ResearchDocument(
                id=document_id,
                project_id=project_id,
                original_filename=original_filename,
                stored_filename=stored_filename,
                storage_key=storage_key,
                mime_type=mime_type,
                file_size=len(content),
                page_count=page_count,
                sha256=sha256,
                extracted_text=extracted_text,
            )

            return self.repository.create(document)

        except IntegrityError as exc:
            self.db.rollback()
            destination.unlink(missing_ok=True)

            raise ResearchDocumentDuplicateError(
                "This document has already been uploaded to this project."
            ) from exc

        except Exception:
            destination.unlink(missing_ok=True)
            raise

    def list_documents(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[ResearchDocument], int]:
        project = self.repository.get_owned_project(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ResearchProjectNotFoundError(
                "Research project not found."
            )

        return self.repository.list_by_project(
            project_id=project_id,
            user_id=user_id,
            offset=offset,
            limit=limit,
        )

    def get_document(
        self,
        document_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchDocument:
        document = self.repository.get_by_id(
            document_id=document_id,
            project_id=project_id,
            user_id=user_id,
        )

        if document is None:
            raise ResearchDocumentNotFoundError(
                "Research document not found."
            )

        return document

    def delete_document(
        self,
        document_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        document = self.get_document(
            document_id=document_id,
            project_id=project_id,
            user_id=user_id,
        )

        storage_key = document.storage_key

        self.repository.delete(document)

        destination = (STORAGE_ROOT / storage_key).resolve()
        storage_root = STORAGE_ROOT.resolve()

        if not destination.is_relative_to(storage_root):
            raise RuntimeError(
                "Invalid document storage path."
            )

        destination.unlink(missing_ok=True)

        parent = destination.parent

        if parent.exists() and not any(parent.iterdir()):
            parent.rmdir()
