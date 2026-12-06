
import uuid

from sqlalchemy.orm import Session

from app.models.research_project import ResearchProject
from app.repositories.research_project_repository import (
    ResearchProjectRepository,
)
from app.schemas.research_project import (
    ResearchProjectCreate,
    ResearchProjectUpdate,
)


class ResearchProjectNotFoundError(Exception):
    """
    Raised when a research project does not exist
    or does not belong to the requested user.
    """


class ResearchProjectService:
    """
    Contains business logic related to research projects.
    """

    def __init__(self, db: Session):
        self.repository = ResearchProjectRepository(db)

    def create_project(
        self,
        user_id: uuid.UUID,
        project_data: ResearchProjectCreate,
    ) -> ResearchProject:
        return self.repository.create(
            user_id=user_id,
            title=project_data.title,
            description=project_data.description,
        )

    def get_projects(
        self,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[ResearchProject]:
        return self.repository.get_all_by_user(
            user_id=user_id,
            offset=offset,
            limit=limit,
        )

    def get_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchProject:
        project = self.repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ResearchProjectNotFoundError(
                "Research project not found."
            )

        return project

    def update_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        project_data: ResearchProjectUpdate,
    ) -> ResearchProject:
        project = self.get_project(
            project_id=project_id,
            user_id=user_id,
        )

        update_data = project_data.model_dump(
            exclude_unset=True,
        )

        for field, value in update_data.items():
            setattr(project, field, value)

        return self.repository.update(project)

    def delete_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        project = self.get_project(
            project_id=project_id,
            user_id=user_id,
        )

        self.repository.delete(project)
