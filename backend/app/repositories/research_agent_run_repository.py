
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.research_agent_run import ResearchAgentRun


class ResearchAgentRunRepository:
    """Database operations for research agent executions."""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        task_id: uuid.UUID,
        agent_name: str,
        agent_role: str,
        execution_type: str,
        current_activity: str,
        input_summary: str | None,
        run_metadata: dict | None = None,
    ) -> ResearchAgentRun:
        run = ResearchAgentRun(
            task_id=task_id,
            agent_name=agent_name,
            agent_role=agent_role,
            execution_type=execution_type,
            status="running",
            current_activity=current_activity,
            input_summary=input_summary,
            run_metadata=run_metadata,
        )

        self.db.add(run)
        self.db.flush()

        return run

    def get_by_id(
        self,
        run_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> ResearchAgentRun | None:
        statement = select(ResearchAgentRun).where(
            ResearchAgentRun.id == run_id,
            ResearchAgentRun.task_id == task_id,
        )

        return self.db.scalar(statement)

    def get_all_by_task(
        self,
        task_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> list[ResearchAgentRun]:
        statement = (
            select(ResearchAgentRun)
            .where(ResearchAgentRun.task_id == task_id)
            .order_by(
                ResearchAgentRun.started_at.asc(),
                ResearchAgentRun.id.asc(),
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
            func.count(ResearchAgentRun.id)
        ).where(
            ResearchAgentRun.task_id == task_id
        )

        return int(self.db.scalar(statement) or 0)

    def update(
        self,
        run: ResearchAgentRun,
        values: dict,
    ) -> ResearchAgentRun:
        for field, value in values.items():
            setattr(run, field, value)

        self.db.flush()

        return run
