
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_project import ResearchProject


class ResearchProjectRepository:
    """
    Handles database operations related to research projects.
    """

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        user_id: uuid.UUID,
        title: str,
        description: str | None = None,
    ) -> ResearchProject:
        project = ResearchProject(
            user_id=user_id,
            title=title,
            description=description,
        )

        self.db.add(project)
        self.db.commit()
        self.db.refresh(project)

        return project

    def get_by_id(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchProject | None:
        statement = select(ResearchProject).where(
            ResearchProject.id == project_id,
            ResearchProject.user_id == user_id,
        )

        return self.db.scalar(statement)

    def get_all_by_user(
        self,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[ResearchProject]:
        statement = (
            select(ResearchProject)
            .where(ResearchProject.user_id == user_id)
            .order_by(ResearchProject.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        project: ResearchProject,
    ) -> ResearchProject:
        self.db.commit()
        self.db.refresh(project)

        return project

    def delete(
        self,
        project: ResearchProject,
    ) -> None:
        self.db.delete(project)
        self.db.commit()
