
import uuid

from sqlalchemy.orm import Session

from app.services.research_task_lifecycle_service import (
    ResearchTaskLifecycleService,
)
from app.workers.research_tasks import execute_research_task


class TaskDispatchError(Exception):
    """Raised when a research task cannot be dispatched."""


class ResearchTaskDispatchService:
    """
    Coordinates task queueing and Celery dispatch.
    """

    def __init__(self, db: Session):
        self.db = db
        self.lifecycle_service = ResearchTaskLifecycleService(db)

    def queue_task(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ):
        task = self.lifecycle_service.transition_task(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
            new_status="queued",
            message="Research task has been added to the queue.",
        )

        try:
            execute_research_task.apply_async(
                args=[str(task.id)],
                task_id=str(task.id),
            )

        except Exception as exc:
            try:
                self.lifecycle_service.transition_task(
                    task_id=task_id,
                    project_id=project_id,
                    user_id=user_id,
                    new_status="failed",
                    message=(
                        "Research task could not be dispatched "
                        "to the Celery worker."
                    ),
                    event_data={
                        "error_type": "celery_dispatch_failed",
                    },
                )

            except Exception:
                self.db.rollback()

            raise TaskDispatchError(
                "Unable to dispatch research task. "
                "Please try again later."
            ) from exc

        return task
