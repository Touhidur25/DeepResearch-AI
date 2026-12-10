
import uuid
from io import BytesIO

from docx import Document
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models.research_document import ResearchDocument
from app.models.research_project import ResearchProject
from app.models.user import User
from app.services.research_document_service import (
    DOCX_MIME_TYPE,
    ResearchDocumentDuplicateError,
    ResearchDocumentNotFoundError,
    ResearchDocumentService,
    ResearchProjectNotFoundError,
    STORAGE_ROOT,
)


def create_test_docx() -> bytes:
    document = Document()

    document.add_heading(
        "DeepResearch AI DOCX Upload Integration Test",
        level=1,
    )

    document.add_paragraph(
        "This paragraph must be extracted and persisted."
    )

    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Feature"
    table.cell(0, 1).text = "Status"
    table.cell(1, 0).text = "DOCX Upload"
    table.cell(1, 1).text = "Working"

    section = document.sections[0]
    section.header.paragraphs[0].text = "DOCX E2E Header"
    section.footer.paragraphs[0].text = "DOCX E2E Footer"

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def main() -> None:
    user_id = uuid.uuid4()
    other_user_id = uuid.uuid4()

    project_id = uuid.uuid4()
    other_project_id = uuid.uuid4()

    email = f"research-docx-e2e-{user_id}@example.test"
    other_email = (
        f"research-docx-e2e-{other_user_id}@example.test"
    )

    db = SessionLocal()
    storage_keys: list[str] = []

    try:
        # 1. Create temporary users.

        user = User(
            id=user_id,
            email=email,
            full_name="Research DOCX E2E User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        other_user = User(
            id=other_user_id,
            email=other_email,
            full_name="Other Research DOCX E2E User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add_all([user, other_user])
        db.flush()

        print("PASS: Temporary users created")

        # 2. Create temporary projects.

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="DOCX Upload E2E Project",
            description="Primary DOCX integration test project.",
            status="active",
        )

        other_project = ResearchProject(
            id=other_project_id,
            user_id=other_user_id,
            title="Other User DOCX Project",
            description="Private project for isolation testing.",
            status="active",
        )

        db.add_all([project, other_project])
        db.commit()

        print("PASS: Temporary projects created")

        service = ResearchDocumentService(db)
        docx_content = create_test_docx()

        # 3. Upload a real DOCX document.

        uploaded = service.upload_document(
            project_id=project_id,
            user_id=user_id,
            filename="research-test.docx",
            content_type=DOCX_MIME_TYPE,
            content=docx_content,
        )

        storage_keys.append(uploaded.storage_key)

        assert uploaded.project_id == project_id
        assert uploaded.original_filename == "research-test.docx"
        assert uploaded.mime_type == DOCX_MIME_TYPE
        assert uploaded.file_size == len(docx_content)
        assert uploaded.page_count == 0
        assert uploaded.sha256

        assert (
            "DeepResearch AI DOCX Upload Integration Test"
            in uploaded.extracted_text
        )

        assert (
            "This paragraph must be extracted and persisted."
            in uploaded.extracted_text
        )

        assert "Feature | Status" in uploaded.extracted_text
        assert "DOCX Upload | Working" in uploaded.extracted_text
        assert "DOCX E2E Header" in uploaded.extracted_text
        assert "DOCX E2E Footer" in uploaded.extracted_text

        stored_file = STORAGE_ROOT / uploaded.storage_key

        assert stored_file.is_file()
        assert stored_file.read_bytes() == docx_content

        print("PASS: Real DOCX uploaded and stored")
        print("PASS: DOCX paragraphs and tables extracted")
        print("PASS: DOCX header and footer extracted")
        print("PASS: DOCX metadata persisted")

        document_id = uploaded.id

        # 4. Verify PostgreSQL persistence using a fresh session.

        db.expire_all()

        persisted = db.scalar(
            select(ResearchDocument).where(
                ResearchDocument.id == document_id
            )
        )

        assert persisted is not None
        assert persisted.project_id == project_id
        assert persisted.extracted_text == uploaded.extracted_text
        assert persisted.sha256 == uploaded.sha256
        assert persisted.mime_type == DOCX_MIME_TYPE

        print(
            "PASS: DOCX metadata and extracted text persisted in PostgreSQL"
        )

        # 5. Verify duplicate upload rejection.

        try:
            service.upload_document(
                project_id=project_id,
                user_id=user_id,
                filename="duplicate.docx",
                content_type=DOCX_MIME_TYPE,
                content=docx_content,
            )

        except ResearchDocumentDuplicateError:
            pass

        else:
            raise AssertionError(
                "Duplicate DOCX upload was unexpectedly accepted."
            )

        print("PASS: Duplicate DOCX upload rejected")

        # 6. Verify document listing and pagination.

        documents, total = service.list_documents(
            project_id=project_id,
            user_id=user_id,
            offset=0,
            limit=10,
        )

        assert total == 1
        assert len(documents) == 1
        assert documents[0].id == document_id

        empty_page, empty_total = service.list_documents(
            project_id=project_id,
            user_id=user_id,
            offset=10,
            limit=10,
        )

        assert empty_total == 1
        assert empty_page == []

        print("PASS: DOCX listing and pagination work")

        # 7. Verify document detail.

        detail = service.get_document(
            document_id=document_id,
            project_id=project_id,
            user_id=user_id,
        )

        assert detail.id == document_id
        assert detail.original_filename == "research-test.docx"
        assert detail.extracted_text == uploaded.extracted_text

        print("PASS: DOCX document detail retrieved")

        # 8. Verify cross-user isolation.

        try:
            service.get_document(
                document_id=document_id,
                project_id=project_id,
                user_id=other_user_id,
            )

        except ResearchDocumentNotFoundError:
            pass

        else:
            raise AssertionError(
                "Another user accessed a private DOCX document."
            )

        print("PASS: Cross-user DOCX access rejected")

        # 9. Verify project ownership isolation.

        try:
            service.list_documents(
                project_id=other_project_id,
                user_id=user_id,
            )

        except ResearchProjectNotFoundError:
            pass

        else:
            raise AssertionError(
                "Another user's project was accessible."
            )

        try:
            service.upload_document(
                project_id=other_project_id,
                user_id=user_id,
                filename="unauthorized.docx",
                content_type=DOCX_MIME_TYPE,
                content=docx_content,
            )

        except ResearchProjectNotFoundError:
            pass

        else:
            raise AssertionError(
                "Upload to another user's project was accepted."
            )

        print("PASS: Cross-project ownership isolation works")

        # 10. Delete the document.

        service.delete_document(
            document_id=document_id,
            project_id=project_id,
            user_id=user_id,
        )

        assert not stored_file.exists()

        deleted_record = db.scalar(
            select(ResearchDocument).where(
                ResearchDocument.id == document_id
            )
        )

        assert deleted_record is None

        print("PASS: DOCX database record deleted")
        print("PASS: Original DOCX file deleted from storage")

        # 11. Verify deleted document cannot be retrieved.

        try:
            service.get_document(
                document_id=document_id,
                project_id=project_id,
                user_id=user_id,
            )

        except ResearchDocumentNotFoundError:
            pass

        else:
            raise AssertionError(
                "Deleted DOCX document was unexpectedly accessible."
            )

        print("PASS: Deleted DOCX is no longer accessible")

        print(
            "\nALL RESEARCH DOCX DATABASE "
            "INTEGRATION CHECKS PASSED"
        )

    finally:
        db.rollback()
        db.close()

        # Cleanup temporary files and database records.

        cleanup_db = SessionLocal()

        try:
            remaining_documents = cleanup_db.scalars(
                select(ResearchDocument).where(
                    ResearchDocument.project_id.in_([
                        project_id,
                        other_project_id,
                    ])
                )
            ).all()

            for document in remaining_documents:
                storage_keys.append(document.storage_key)

            for storage_key in set(storage_keys):
                destination = (
                    STORAGE_ROOT / storage_key
                ).resolve()

                storage_root = STORAGE_ROOT.resolve()

                if destination.is_relative_to(storage_root):
                    destination.unlink(missing_ok=True)

                    parent = destination.parent

                    if parent.exists() and not any(parent.iterdir()):
                        parent.rmdir()

            cleanup_db.execute(
                delete(ResearchDocument).where(
                    ResearchDocument.project_id.in_([
                        project_id,
                        other_project_id,
                    ])
                )
            )

            cleanup_db.execute(
                delete(ResearchProject).where(
                    ResearchProject.id.in_([
                        project_id,
                        other_project_id,
                    ])
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id.in_([
                        user_id,
                        other_user_id,
                    ])
                )
            )

            cleanup_db.commit()

            print(
                "PASS: Temporary DOCX files and database records cleaned up"
            )

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()


if __name__ == "__main__":
    main()
