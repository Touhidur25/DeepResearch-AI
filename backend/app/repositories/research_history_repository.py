
import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask


class ResearchHistoryRepository:
    """
    Retrieves research history across all projects owned by a user.
    """

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _build_filters(
        user_id: uuid.UUID,
        *,
        query: str | None = None,
        status: str | None = None,
        mode: str | None = None,
        depth: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ):
        filters = [
            ResearchProject.user_id == user_id,
        ]

        if query:
            search = f"%{query.strip()}%"
            filters.append(
                or_(
                    ResearchTask.topic.ilike(search),
                    ResearchProject.title.ilike(search),
                )
            )

        if status:
            filters.append(ResearchTask.status == status)

        if mode:
            filters.append(ResearchTask.mode == mode)

        if depth:
            filters.append(ResearchTask.depth == depth)

        if date_from:
            filters.append(
                ResearchTask.created_at >= date_from
            )

        if date_to:
            filters.append(
                ResearchTask.created_at <= date_to
            )

        return filters

    def list_history(
        self,
        user_id: uuid.UUID,
        *,
        query: str | None = None,
        status: str | None = None,
        mode: str | None = None,
        depth: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        sort_order: Literal["asc", "desc"] = "desc",
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[tuple], int]:
        filters = self._build_filters(
            user_id,
            query=query,
            status=status,
            mode=mode,
            depth=depth,
            date_from=date_from,
            date_to=date_to,
        )

        count_statement = (
            select(func.count(ResearchTask.id))
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .where(*filters)
        )

        total = self.db.scalar(count_statement) or 0

        statement = (
            select(
                ResearchTask,
                ResearchProject,
                ResearchResult,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .outerjoin(
                ResearchResult,
                ResearchResult.task_id == ResearchTask.id,
            )
            .where(*filters)
        )

        if sort_order == "asc":
            statement = statement.order_by(
                ResearchTask.created_at.asc(),
                ResearchTask.id.asc(),
            )
        else:
            statement = statement.order_by(
                ResearchTask.created_at.desc(),
                ResearchTask.id.desc(),
            )

        statement = statement.offset(offset).limit(limit)

        rows = self.db.execute(statement).all()

        return list(rows), total

    def get_history_detail(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple | None:
        statement = (
            select(
                ResearchTask,
                ResearchProject,
                ResearchResult,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .outerjoin(
                ResearchResult,
                ResearchResult.task_id == ResearchTask.id,
            )
            .where(
                ResearchTask.id == task_id,
                ResearchProject.user_id == user_id,
            )
        )

        return self.db.execute(statement).one_or_none()
