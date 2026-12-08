
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.research_debate import ResearchDebate


class ResearchDebateRepository:
    """Database operations for research debate sessions."""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        task_id: uuid.UUID,
        proposition: str,
        focus: str | None = None,
    ) -> ResearchDebate:
        debate = ResearchDebate(
            task_id=task_id,
            proposition=proposition,
            focus=focus,
            status="pending",
            result={},
        )

        self.db.add(debate)
        self.db.flush()

        return debate

    def get_by_id(
        self,
        debate_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> ResearchDebate | None:
        statement = select(ResearchDebate).where(
            ResearchDebate.id == debate_id,
            ResearchDebate.task_id == task_id,
        )

        return self.db.scalar(statement)

    def get_by_task(
        self,
        task_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[ResearchDebate]:
        statement = (
            select(ResearchDebate)
            .where(ResearchDebate.task_id == task_id)
            .order_by(
                ResearchDebate.created_at.desc(),
                ResearchDebate.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def count_by_task(
        self,
        task_id: uuid.UUID,
    ) -> int:
        statement = select(
            func.count(ResearchDebate.id)
        ).where(
            ResearchDebate.task_id == task_id
        )

        return self.db.scalar(statement) or 0

    def update(
        self,
        debate: ResearchDebate,
    ) -> ResearchDebate:
        self.db.add(debate)
        self.db.flush()

        return debate
