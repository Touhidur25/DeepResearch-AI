
import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.research_library_item import ResearchLibraryItem
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask


class ResearchLibraryRepository:
    """
    Database operations for a user's saved research library.
    """

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _base_statement(user_id: uuid.UUID):
        return (
            select(
                ResearchLibraryItem,
                ResearchTask,
                ResearchProject,
                ResearchResult,
            )
            .join(
                ResearchTask,
                ResearchLibraryItem.task_id == ResearchTask.id,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .join(
                ResearchResult,
                ResearchResult.task_id == ResearchTask.id,
            )
            .where(
                ResearchLibraryItem.user_id == user_id,
                ResearchProject.user_id == user_id,
            )
        )

    @staticmethod
    def _build_filters(
        *,
        query: str | None = None,
        project_id: uuid.UUID | None = None,
        mode: str | None = None,
        depth: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ):
        filters = []

        if query:
            search = f"%{query.strip()}%"
            filters.append(
                or_(
                    ResearchTask.topic.ilike(search),
                    ResearchProject.title.ilike(search),
                )
            )

        if project_id:
            filters.append(
                ResearchProject.id == project_id
            )

        if mode:
            filters.append(
                ResearchTask.mode == mode
            )

        if depth:
            filters.append(
                ResearchTask.depth == depth
            )

        if date_from:
            filters.append(
                ResearchLibraryItem.created_at >= date_from
            )

        if date_to:
            filters.append(
                ResearchLibraryItem.created_at <= date_to
            )

        return filters

    def get_task_for_save(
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
            .join(
                ResearchResult,
                ResearchResult.task_id == ResearchTask.id,
            )
            .where(
                ResearchTask.id == task_id,
                ResearchProject.user_id == user_id,
            )
        )

        return self.db.execute(statement).one_or_none()

    def get_item_by_task(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchLibraryItem | None:
        statement = select(
            ResearchLibraryItem
        ).where(
            ResearchLibraryItem.task_id == task_id,
            ResearchLibraryItem.user_id == user_id,
        )

        return self.db.scalar(statement)

    def create_item(
        self,
        *,
        user_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> ResearchLibraryItem:
        item = ResearchLibraryItem(
            user_id=user_id,
            task_id=task_id,
        )

        self.db.add(item)

        try:
            self.db.commit()
            self.db.refresh(item)

        except IntegrityError:
            self.db.rollback()
            raise ValueError(
                "This research is already saved in your library."
            ) from None

        return item

    def list_items(
        self,
        user_id: uuid.UUID,
        *,
        query: str | None = None,
        project_id: uuid.UUID | None = None,
        mode: str | None = None,
        depth: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        sort_order: Literal["asc", "desc"] = "desc",
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[tuple], int]:
        filters = self._build_filters(
            query=query,
            project_id=project_id,
            mode=mode,
            depth=depth,
            date_from=date_from,
            date_to=date_to,
        )

        count_statement = (
            select(
                func.count(ResearchLibraryItem.id)
            )
            .join(
                ResearchTask,
                ResearchLibraryItem.task_id == ResearchTask.id,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .join(
                ResearchResult,
                ResearchResult.task_id == ResearchTask.id,
            )
            .where(
                ResearchLibraryItem.user_id == user_id,
                ResearchProject.user_id == user_id,
                *filters,
            )
        )

        total = self.db.scalar(count_statement) or 0

        statement = self._base_statement(user_id).where(
            *filters
        )

        if sort_order == "asc":
            statement = statement.order_by(
                ResearchLibraryItem.created_at.asc(),
                ResearchLibraryItem.id.asc(),
            )
        else:
            statement = statement.order_by(
                ResearchLibraryItem.created_at.desc(),
                ResearchLibraryItem.id.desc(),
            )

        statement = statement.offset(offset).limit(limit)

        rows = self.db.execute(statement).all()

        return list(rows), total

    def get_item_detail(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple | None:
        statement = self._base_statement(user_id).where(
            ResearchTask.id == task_id
        )

        return self.db.execute(statement).one_or_none()

    def delete_item(
        self,
        item: ResearchLibraryItem,
    ) -> None:
        self.db.delete(item)
        self.db.commit()
