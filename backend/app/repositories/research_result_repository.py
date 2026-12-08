
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_result import ResearchResult


class ResearchResultRepository:
    """Database operations for research results."""

    def __init__(self, db: Session):
        self.db = db

    def create_or_update(
        self,
        task_id: uuid.UUID,
        result: dict[str, Any],
    ) -> ResearchResult:
        statement = select(ResearchResult).where(
            ResearchResult.task_id == task_id
        )

        existing = self.db.scalar(statement)

        if existing is not None:
            existing.result = result
            return existing

        research_result = ResearchResult(
            task_id=task_id,
            result=result,
        )

        self.db.add(research_result)

        return research_result

    def get_by_task(
        self,
        task_id: uuid.UUID,
    ) -> ResearchResult | None:
        statement = select(ResearchResult).where(
            ResearchResult.task_id == task_id
        )

        return self.db.scalar(statement)

    def delete_by_task(
        self,
        task_id: uuid.UUID,
    ) -> bool:
        research_result = self.get_by_task(task_id)

        if research_result is None:
            return False

        self.db.delete(research_result)

        return True
