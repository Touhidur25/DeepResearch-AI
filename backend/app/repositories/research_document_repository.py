import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.research_document import ResearchDocument
from app.models.research_project import ResearchProject


class ResearchDocumentRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_owned_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchProject | None:
        statement = select(ResearchProject).where(
            ResearchProject.id == project_id,
            ResearchProject.user_id == user_id,
        )

        return self.db.scalar(statement)

    def get_by_id(
        self,
        document_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchDocument | None:
        statement = (
            select(ResearchDocument)
            .join(
                ResearchProject,
                ResearchProject.id == ResearchDocument.project_id,
            )
            .where(
                ResearchDocument.id == document_id,
                ResearchDocument.project_id == project_id,
                ResearchProject.user_id == user_id,
            )
        )

        return self.db.scalar(statement)

    def get_by_hash(
        self,
        project_id: uuid.UUID,
        sha256: str,
    ) -> ResearchDocument | None:
        statement = select(ResearchDocument).where(
            ResearchDocument.project_id == project_id,
            ResearchDocument.sha256 == sha256,
        )

        return self.db.scalar(statement)

    def create(
        self,
        document: ResearchDocument,
    ) -> ResearchDocument:
        try:
            self.db.add(document)
            self.db.commit()
            self.db.refresh(document)
            return document
        except Exception:
            self.db.rollback()
            raise

    def list_by_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[ResearchDocument], int]:
        base_statement = (
            select(ResearchDocument)
            .join(
                ResearchProject,
                ResearchProject.id == ResearchDocument.project_id,
            )
            .where(
                ResearchDocument.project_id == project_id,
                ResearchProject.user_id == user_id,
            )
        )

        count_statement = (
            select(func.count(ResearchDocument.id))
            .select_from(ResearchDocument)
            .join(
                ResearchProject,
                ResearchProject.id == ResearchDocument.project_id,
            )
            .where(
                ResearchDocument.project_id == project_id,
                ResearchProject.user_id == user_id,
            )
        )

        total = self.db.scalar(count_statement) or 0

        statement = (
            base_statement
            .order_by(ResearchDocument.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        documents = list(self.db.scalars(statement).all())

        return documents, total

    def update_analysis(
        self,
        *,
        document: ResearchDocument,
        analysis: dict[str, Any],
        analysis_model: str,
        analysis_version: int,
        analysis_source_sha256: str,
        analysis_generated_at: datetime,
    ) -> ResearchDocument:
        try:
            document.analysis = analysis
            document.analysis_model = analysis_model
            document.analysis_version = analysis_version
            document.analysis_source_sha256 = analysis_source_sha256
            document.analysis_generated_at = analysis_generated_at

            self.db.add(document)
            self.db.commit()
            self.db.refresh(document)

            return document

        except Exception:
            self.db.rollback()
            raise

    def delete(
        self,
        document: ResearchDocument,
    ) -> None:
        try:
            self.db.delete(document)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise