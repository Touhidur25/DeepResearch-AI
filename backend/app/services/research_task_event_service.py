
import uuid

from sqlalchemy.orm import Session

from app.models.research_task_event import ResearchTaskEvent
from app.repositories.research_project_repository import (
    ResearchProjectRepository,
)
from app.repositories.research_task_event_repository import (
    ResearchTaskEventRepository,
)
from app.repositories.research_task_repository import (
    ResearchTaskRepository,
)
from app.schemas.research_task_event import ResearchTaskEventCreate


class ResearchProjectNotFoundError(Exception):
    """Raised when a project does not exist or does not belong to the user."""


class ResearchTaskNotFoundError(Exception):
    """Raised when a research task cannot be found."""


class ResearchTaskEventNotFoundError(Exception):
    """Raised when a research task event cannot be found."""


class ResearchTaskEventService:
    """
    Contains business logic related to research task events.
    """

    def __init__(self, db: Session):
        self.db = db

        self.event_repository = ResearchTaskEventRepository(db)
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

    def create_event(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        event_data: ResearchTaskEventCreate,
    ) -> ResearchTaskEvent:
        self._validate_task_ownership(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        return self.event_repository.create(
            task_id=task_id,
            event_data=event_data,
        )

    def get_events(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> list[ResearchTaskEvent]:
        self._validate_task_ownership(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        return self.event_repository.get_all_by_task(
            task_id=task_id,
            offset=offset,
            limit=limit,
        )

    def get_event(
        self,
        event_id: uuid.UUID,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchTaskEvent:
        self._validate_task_ownership(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        event = self.event_repository.get_by_id(
            event_id=event_id,
            task_id=task_id,
        )

        if event is None:
            raise ResearchTaskEventNotFoundError(
                "Research task event not found."
            )

        return event

    def get_events_after(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        last_event_id: uuid.UUID | None = None,
        limit: int = 100,
    ) -> tuple[list[ResearchTaskEvent], str]:
        """
        Retrieve persisted events after the supplied cursor.

        Returns:
            A tuple containing the events and current task status.
        """

        task = self._validate_task_ownership(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        cursor = None

        if last_event_id is not None:
            cursor = self.event_repository.get_by_id(
                event_id=last_event_id,
                task_id=task_id,
            )

            if cursor is None:
                raise ResearchTaskEventNotFoundError(
                    "Last-Event-ID does not belong to this research task."
                )

        events = self.event_repository.get_after(
            task_id=task_id,
            cursor=cursor,
            limit=limit,
        )

        return events, task.status
