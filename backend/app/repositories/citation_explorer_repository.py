
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_result import ResearchResult


class CitationExplorerRepository:
    """Read-only access to persisted research result data."""

    def __init__(self, db: Session):
        self.db = db

    def get_result_by_task(
        self,
        task_id: uuid.UUID,
    ) -> ResearchResult | None:
        statement = select(ResearchResult).where(
            ResearchResult.task_id == task_id
        )

        return self.db.scalar(statement)
