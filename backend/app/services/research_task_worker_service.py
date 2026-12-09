
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_task import ResearchTask
from app.models.research_task_event import ResearchTaskEvent
from app.repositories.research_task_event_repository import (
    ResearchTaskEventRepository,
)


class ResearchTaskWorkerService:
    """
    Manages research task lifecycle from the Celery worker.
    """

    def __init__(self, db: Session):
        self.db = db
        self.event_repository = ResearchTaskEventRepository(db)

    def start_task(self, task_id: uuid.UUID) -> bool:
        """
        Atomically move a queued task to running.
        """

        try:
            statement = (
                select(ResearchTask)
                .where(ResearchTask.id == task_id)
                .execution_options(populate_existing=True)
                .with_for_update()
            )

            task = self.db.scalar(statement)

            if task is None or task.status != "queued":
                self.db.rollback()
                return False

            task.status = "running"

            self.event_repository.add(
                task_id=task.id,
                event_type="worker_started",
                status="running",
                message="Research task has been picked up by a worker.",
                progress=task.progress,
                event_data={"worker_action": "start"},
            )

            self.db.commit()

            return True

        except Exception:
            self.db.rollback()
            raise

    def update_progress(
        self,
        task_id: uuid.UUID,
        progress: int,
        message: str,
        event_data: dict | None = None,
    ) -> bool:
        """
        Update task progress and persist meaningful progress events.

        A progress event is created when:
        - The overall progress percentage increases.
        - The percentage stays the same but the progress metadata changes.

        Identical snapshots are skipped to avoid duplicate events.
        """

        if (
            not isinstance(progress, int)
            or isinstance(progress, bool)
            or not 0 <= progress <= 100
        ):
            raise ValueError(
                "Progress must be an integer between 0 and 100."
            )

        try:
            statement = (
                select(ResearchTask)
                .where(ResearchTask.id == task_id)
                .execution_options(populate_existing=True)
                .with_for_update()
            )

            task = self.db.scalar(statement)

            if task is None or task.status != "running":
                self.db.rollback()
                return False

            if progress < task.progress:
                raise ValueError(
                    "Task progress cannot decrease."
                )

            if progress == task.progress:
                # Preserve the original behavior when no metadata
                # is provided: equal progress does not create an event.
                if event_data is None:
                    self.db.rollback()
                    return True

                latest_event_statement = (
                    select(ResearchTaskEvent)
                    .where(
                        ResearchTaskEvent.task_id == task.id,
                        ResearchTaskEvent.event_type == "progress_updated",
                    )
                    .order_by(
                        ResearchTaskEvent.created_at.desc(),
                        ResearchTaskEvent.id.desc(),
                    )
                    .limit(1)
                )

                latest_event = self.db.scalar(
                    latest_event_statement
                )

                # Skip only when the latest progress snapshot is
                # identical in percentage, message and metadata.
                if (
                    latest_event is not None
                    and latest_event.progress == progress
                    and latest_event.message == message
                    and latest_event.event_data == event_data
                ):
                    self.db.rollback()
                    return True

            task.progress = progress

            self.event_repository.add(
                task_id=task.id,
                event_type="progress_updated",
                status=task.status,
                message=message,
                progress=progress,
                event_data=event_data,
            )

            self.db.commit()

            return True

        except Exception:
            self.db.rollback()
            raise

    def is_cancelled(self, task_id: uuid.UUID) -> bool:
        """
        Read the latest task status directly from the database.

        A scalar query avoids relying on a potentially stale ORM
        object in the current session identity map.
        """

        statement = select(ResearchTask.status).where(
            ResearchTask.id == task_id
        )

        status = self.db.scalar(statement)

        return status is None or status == "cancelled"

    def complete_task(
        self,
        task_id: uuid.UUID,
        message: str = "Research task completed successfully.",
    ) -> bool:
        """
        Mark a running task as completed.

        This method commits all pending database operations in the
        current session together with the completion status and event.
        """

        try:
            statement = (
                select(ResearchTask)
                .where(ResearchTask.id == task_id)
                .execution_options(populate_existing=True)
                .with_for_update()
            )

            task = self.db.scalar(statement)

            if task is None or task.status != "running":
                self.db.rollback()
                return False

            task.status = "completed"
            task.progress = 100

            self.event_repository.add(
                task_id=task.id,
                event_type="status_changed",
                status="completed",
                message=message,
                progress=100,
                event_data={"worker_action": "complete"},
            )

            self.db.commit()

            return True

        except Exception:
            self.db.rollback()
            raise

    def fail_task(
        self,
        task_id: uuid.UUID,
        message: str,
        event_data: dict | None = None,
    ) -> bool:
        """
        Mark a queued or running task as failed.
        """

        try:
            statement = (
                select(ResearchTask)
                .where(ResearchTask.id == task_id)
                .execution_options(populate_existing=True)
                .with_for_update()
            )

            task = self.db.scalar(statement)

            if task is None or task.status not in {"queued", "running"}:
                self.db.rollback()
                return False

            task.status = "failed"

            self.event_repository.add(
                task_id=task.id,
                event_type="status_changed",
                status="failed",
                message=message,
                progress=task.progress,
                event_data=event_data,
            )

            self.db.commit()

            return True

        except Exception:
            self.db.rollback()
            raise
