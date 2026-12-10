
import uuid

from sqlalchemy.orm import Session

from app.models.research_task import ResearchTask
from app.repositories.research_project_repository import (
    ResearchProjectRepository,
)
from app.repositories.research_task_repository import (
    ResearchTaskRepository,
)
from app.schemas.research_task import (
    ResearchTaskCreate,
    ResearchTaskUpdate,
)


class ResearchProjectNotFoundError(Exception):
    """Raised when a project does not exist or belong to the user."""


class ResearchTaskNotFoundError(Exception):
    """Raised when a research task cannot be found."""


class ResearchTaskService:
    """
    Contains business logic related to research tasks.
    """

    def __init__(self, db: Session):
        self.db = db
        self.task_repository = ResearchTaskRepository(db)
        self.project_repository = ResearchProjectRepository(db)

    def create_task(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        task_data: ResearchTaskCreate,
    ) -> ResearchTask:
        project = self.project_repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ResearchProjectNotFoundError(
                "Research project not found."
            )

        return self.task_repository.create(
            project_id=project_id,
            topic=task_data.topic,
            depth=task_data.depth,
            mode=task_data.mode,
            output_language=task_data.output_language,
            max_sources=task_data.max_sources,
            additional_instructions=task_data.additional_instructions,
            custom_urls=task_data.custom_urls,
        )

    def get_tasks(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[ResearchTask]:
        project = self.project_repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ResearchProjectNotFoundError(
                "Research project not found."
            )

        return self.task_repository.get_all_by_project(
            project_id=project_id,
            offset=offset,
            limit=limit,
        )

    def get_task(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchTask:
        project = self.project_repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ResearchProjectNotFoundError(
                "Research project not found."
            )

        task = self.task_repository.get_by_id(
            task_id=task_id,
            project_id=project_id,
        )

        if task is None:
            raise ResearchTaskNotFoundError(
                "Research task not found."
            )

        return task

    def update_task(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        task_data: ResearchTaskUpdate,
    ) -> ResearchTask:
        task = self.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        update_data = task_data.model_dump(
            exclude_unset=True,
        )

        if not update_data:
            raise ValueError(
                "At least one field must be provided."
            )

        for field, value in update_data.items():
            setattr(task, field, value)

        return self.task_repository.update(task)

    def delete_task(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        task = self.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        self.task_repository.delete(task)
