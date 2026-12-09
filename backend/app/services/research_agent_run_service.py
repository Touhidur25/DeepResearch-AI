
import uuid

from sqlalchemy.orm import Session

from app.models.research_agent_run import ResearchAgentRun
from app.repositories.research_agent_run_repository import (
    ResearchAgentRunRepository,
)
from app.repositories.research_project_repository import (
    ResearchProjectRepository,
)
from app.repositories.research_task_repository import (
    ResearchTaskRepository,
)


class ResearchAgentProjectNotFoundError(Exception):
    """Raised when a project does not exist or is not owned by the user."""


class ResearchAgentTaskNotFoundError(Exception):
    """Raised when a task does not belong to the requested project."""


class ResearchAgentRunNotFoundError(Exception):
    """Raised when an agent run cannot be found."""


class ResearchAgentRunService:
    """Business logic for retrieving agent execution records."""

    def __init__(self, db: Session):
        self.db = db

        self.run_repository = ResearchAgentRunRepository(db)
        self.task_repository = ResearchTaskRepository(db)
        self.project_repository = ResearchProjectRepository(db)

    def _validate_task_ownership(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ):
        project = self.project_repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ResearchAgentProjectNotFoundError(
                "Research project not found."
            )

        task = self.task_repository.get_by_id(
            task_id=task_id,
            project_id=project_id,
        )

        if task is None:
            raise ResearchAgentTaskNotFoundError(
                "Research task not found."
            )

        return task

    def get_runs(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[ResearchAgentRun], int]:
        self._validate_task_ownership(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        runs = self.run_repository.get_all_by_task(
            task_id=task_id,
            offset=offset,
            limit=limit,
        )

        total = self.run_repository.count_by_task(task_id)

        return runs, total

    def get_run(
        self,
        run_id: uuid.UUID,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchAgentRun:
        self._validate_task_ownership(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        run = self.run_repository.get_by_id(
            run_id=run_id,
            task_id=task_id,
        )

        if run is None:
            raise ResearchAgentRunNotFoundError(
                "Research agent run not found."
            )

        return run
