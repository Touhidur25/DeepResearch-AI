
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_task_event import ResearchTaskEvent
from app.schemas.research_task_event import ResearchTaskEventCreate


class ResearchTaskEventRepository:
    """
    Handles database operations related to research task events.
    """

    def __init__(self, db: Session):
        self.db = db

    def add(
        self,
        task_id: uuid.UUID,
        event_type: str,
        message: str,
        status: str | None = None,
        progress: int | None = None,
        event_data: dict | None = None,
    ) -> ResearchTaskEvent:
        """
        Add an event without committing the transaction.

        This allows task updates and event creation
        to be committed atomically by the service layer.
        """

        event = ResearchTaskEvent(
            task_id=task_id,
            event_type=event_type,
            status=status,
            message=message,
            progress=progress,
            event_data=event_data,
        )

        self.db.add(event)
        self.db.flush()

        return event

    def create(
        self,
        task_id: uuid.UUID,
        event_data: ResearchTaskEventCreate,
    ) -> ResearchTaskEvent:
        event = self.add(
            task_id=task_id,
            event_type=event_data.event_type,
            status=event_data.status,
            message=event_data.message,
            progress=event_data.progress,
            event_data=event_data.event_data,
        )

        self.db.commit()
        self.db.refresh(event)

        return event

    def get_by_id(
        self,
        event_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> ResearchTaskEvent | None:
        statement = select(ResearchTaskEvent).where(
            ResearchTaskEvent.id == event_id,
            ResearchTaskEvent.task_id == task_id,
        )

        return self.db.scalar(statement)

    def get_all_by_task(
        self,
        task_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> list[ResearchTaskEvent]:
        statement = (
            select(ResearchTaskEvent)
            .where(ResearchTaskEvent.task_id == task_id)
            .order_by(ResearchTaskEvent.created_at.asc())
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())
