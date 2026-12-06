
import uuid

from sqlalchemy.orm import Session

from app.models.research_task import ResearchTask
from app.repositories.research_project_repository import (
    ResearchProjectRepository,
)
from app.repositories.research_task_event_repository import (
    ResearchTaskEventRepository,
)
from app.repositories.research_task_repository import (
    ResearchTaskRepository,
)


class ResearchProjectNotFoundError(Exception):
    """Raised when a project does not exist or belong to the user."""


class ResearchTaskNotFoundError(Exception):
    """Raised when a research task cannot be found."""


class InvalidTaskTransitionError(Exception):
    """Raised when a task status transition is not allowed."""


class InvalidTaskProgressError(Exception):
    """Raised when a task progress update is invalid."""


class ResearchTaskLifecycleService:
    """
    Manages research task lifecycle, progress and event history.
    """

    ALLOWED_TRANSITIONS = {
        "pending": {"queued", "cancelled"},
        "queued": {"running", "failed", "cancelled"},
        "running": {"completed", "failed", "cancelled"},
        "completed": set(),
        "failed": set(),
        "cancelled": set(),
    }

    def __init__(self, db: Session):
        self.db = db

        self.task_repository = ResearchTaskRepository(db)
        self.project_repository = ResearchProjectRepository(db)
        self.event_repository = ResearchTaskEventRepository(db)

    def _get_owned_task(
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

        task = self.task_repository.get_by_id_for_update(
            task_id=task_id,
            project_id=project_id,
        )

        if task is None:
            raise ResearchTaskNotFoundError(
                "Research task not found."
            )

        return task

    def transition_task(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        new_status: str,
        message: str | None = None,
        event_data: dict | None = None,
    ) -> ResearchTask:
        """
        Change task status and record an event atomically.
        """

        try:
            task = self._get_owned_task(
                task_id=task_id,
                project_id=project_id,
                user_id=user_id,
            )

            allowed_statuses = self.ALLOWED_TRANSITIONS.get(
                task.status,
                set(),
            )

            if new_status not in allowed_statuses:
                raise InvalidTaskTransitionError(
                    f"Cannot change task status from "
                    f"'{task.status}' to '{new_status}'."
                )

            task.status = new_status

            if new_status == "completed":
                task.progress = 100

            event_message = message or (
                f"Research task status changed to {new_status}."
            )

            self.event_repository.add(
                task_id=task.id,
                event_type="status_changed",
                status=new_status,
                message=event_message,
                progress=task.progress,
                event_data=event_data,
            )

            self.db.commit()
            self.db.refresh(task)

            return task

        except Exception:
            self.db.rollback()
            raise

    def update_progress(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        progress: int,
        message: str | None = None,
        event_data: dict | None = None,
    ) -> ResearchTask:
        """
        Update task progress and record the event atomically.
        """

        try:
            task = self._get_owned_task(
                task_id=task_id,
                project_id=project_id,
                user_id=user_id,
            )

            if task.status != "running":
                raise InvalidTaskProgressError(
                    "Progress can only be updated while "
                    "the research task is running."
                )

            if not isinstance(progress, int) or isinstance(progress, bool):
                raise InvalidTaskProgressError(
                    "Progress must be an integer."
                )

            if not 0 <= progress <= 100:
                raise InvalidTaskProgressError(
                    "Progress must be between 0 and 100."
                )

            if progress < task.progress:
                raise InvalidTaskProgressError(
                    "Task progress cannot decrease."
                )

            if progress == task.progress:
                self.db.rollback()
                return task

            task.progress = progress

            self.event_repository.add(
                task_id=task.id,
                event_type="progress_updated",
                status=task.status,
                message=message or (
                    f"Research task progress updated to {progress}%."
                ),
                progress=progress,
                event_data=event_data,
            )

            self.db.commit()
            self.db.refresh(task)

            return task

        except Exception:
            self.db.rollback()
            raise
