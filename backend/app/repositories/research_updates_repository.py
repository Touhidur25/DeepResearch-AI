
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.research_library_item import ResearchLibraryItem
from app.models.research_project import ResearchProject
from app.models.research_task import ResearchTask
from app.models.research_update_item import ResearchUpdateItem
from app.models.research_update_monitor import ResearchUpdateMonitor


class ResearchUpdatesRepository:
    """
    Database operations for research update monitors and update history.
    """

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _monitor_statement():
        return (
            select(
                ResearchUpdateMonitor,
                ResearchLibraryItem,
                ResearchTask,
                ResearchProject,
            )
            .join(
                ResearchLibraryItem,
                ResearchUpdateMonitor.library_item_id
                == ResearchLibraryItem.id,
            )
            .join(
                ResearchTask,
                ResearchLibraryItem.task_id == ResearchTask.id,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
        )

    @staticmethod
    def _owned_monitor_filters(user_id: uuid.UUID):
        return (
            ResearchLibraryItem.user_id == user_id,
            ResearchProject.user_id == user_id,
        )

    def get_library_item(
        self,
        library_item_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple | None:
        statement = (
            select(
                ResearchLibraryItem,
                ResearchTask,
                ResearchProject,
            )
            .join(
                ResearchTask,
                ResearchLibraryItem.task_id == ResearchTask.id,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .where(
                ResearchLibraryItem.id == library_item_id,
                ResearchLibraryItem.user_id == user_id,
                ResearchProject.user_id == user_id,
            )
        )

        return self.db.execute(statement).one_or_none()

    def get_monitor_by_library_item(
        self,
        library_item_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple | None:
        statement = self._monitor_statement().where(
            ResearchUpdateMonitor.library_item_id == library_item_id,
            *self._owned_monitor_filters(user_id),
        )

        return self.db.execute(statement).one_or_none()

    def get_monitor(
        self,
        monitor_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple | None:
        statement = self._monitor_statement().where(
            ResearchUpdateMonitor.id == monitor_id,
            *self._owned_monitor_filters(user_id),
        )

        return self.db.execute(statement).one_or_none()

    def create_monitor(
        self,
        *,
        library_item_id: uuid.UUID,
        interval_hours: int,
    ) -> ResearchUpdateMonitor:
        now = datetime.now(timezone.utc)

        monitor = ResearchUpdateMonitor(
            library_item_id=library_item_id,
            interval_hours=interval_hours,
            is_active=True,
            next_check_at=now + timedelta(hours=interval_hours),
        )

        self.db.add(monitor)

        try:
            self.db.commit()
            self.db.refresh(monitor)

        except IntegrityError:
            self.db.rollback()
            raise ValueError(
                "An update monitor already exists for this research."
            ) from None

        return monitor

    def list_monitors(
        self,
        user_id: uuid.UUID,
        *,
        active_only: bool = False,
        offset: int = 0,
        limit: int = 20,
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> tuple[list[tuple], int]:
        filters = list(
            self._owned_monitor_filters(user_id)
        )

        if active_only:
            filters.append(
                ResearchUpdateMonitor.is_active.is_(True)
            )

        count_statement = (
            select(func.count(ResearchUpdateMonitor.id))
            .join(
                ResearchLibraryItem,
                ResearchUpdateMonitor.library_item_id
                == ResearchLibraryItem.id,
            )
            .join(
                ResearchTask,
                ResearchLibraryItem.task_id == ResearchTask.id,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .where(*filters)
        )

        total = self.db.scalar(count_statement) or 0

        statement = self._monitor_statement().where(*filters)

        if sort_order == "asc":
            statement = statement.order_by(
                ResearchUpdateMonitor.created_at.asc(),
                ResearchUpdateMonitor.id.asc(),
            )
        else:
            statement = statement.order_by(
                ResearchUpdateMonitor.created_at.desc(),
                ResearchUpdateMonitor.id.desc(),
            )

        rows = self.db.execute(
            statement.offset(offset).limit(limit)
        ).all()

        return list(rows), total

    def update_monitor(
        self,
        monitor: ResearchUpdateMonitor,
        *,
        interval_hours: int | None = None,
        is_active: bool | None = None,
    ) -> ResearchUpdateMonitor:
        if interval_hours is not None:
            monitor.interval_hours = interval_hours

            if monitor.is_active:
                monitor.next_check_at = (
                    datetime.now(timezone.utc)
                    + timedelta(hours=interval_hours)
                )

        if is_active is not None:
            monitor.is_active = is_active

            if is_active:
                monitor.next_check_at = (
                    datetime.now(timezone.utc)
                    + timedelta(hours=monitor.interval_hours)
                )
            else:
                monitor.next_check_at = None

        try:
            self.db.commit()
            self.db.refresh(monitor)

        except IntegrityError:
            self.db.rollback()
            raise ValueError(
                "Unable to update research monitor."
            ) from None

        return monitor

    def delete_monitor(
        self,
        monitor: ResearchUpdateMonitor,
    ) -> None:
        self.db.delete(monitor)
        self.db.commit()

    def list_updates(
        self,
        monitor_id: uuid.UUID,
        *,
        query: str | None = None,
        unread_only: bool = False,
        offset: int = 0,
        limit: int = 20,
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> tuple[list[ResearchUpdateItem], int]:
        filters = [
            ResearchUpdateItem.monitor_id == monitor_id
        ]

        if unread_only:
            filters.append(
                ResearchUpdateItem.is_read.is_(False)
            )

        if query:
            search = f"%{query.strip()}%"
            filters.append(
                or_(
                    ResearchUpdateItem.title.ilike(search),
                    ResearchUpdateItem.url.ilike(search),
                    ResearchUpdateItem.content.ilike(search),
                )
            )

        count_statement = select(
            func.count(ResearchUpdateItem.id)
        ).where(*filters)

        total = self.db.scalar(count_statement) or 0

        statement = select(
            ResearchUpdateItem
        ).where(*filters)

        if sort_order == "asc":
            statement = statement.order_by(
                ResearchUpdateItem.detected_at.asc(),
                ResearchUpdateItem.id.asc(),
            )
        else:
            statement = statement.order_by(
                ResearchUpdateItem.detected_at.desc(),
                ResearchUpdateItem.id.desc(),
            )

        rows = self.db.scalars(
            statement.offset(offset).limit(limit)
        ).all()

        return list(rows), total

    def get_update_for_user(
        self,
        update_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchUpdateItem | None:
        statement = (
            select(ResearchUpdateItem)
            .join(
                ResearchUpdateMonitor,
                ResearchUpdateItem.monitor_id
                == ResearchUpdateMonitor.id,
            )
            .join(
                ResearchLibraryItem,
                ResearchUpdateMonitor.library_item_id
                == ResearchLibraryItem.id,
            )
            .join(
                ResearchTask,
                ResearchLibraryItem.task_id == ResearchTask.id,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .where(
                ResearchUpdateItem.id == update_id,
                ResearchLibraryItem.user_id == user_id,
                ResearchProject.user_id == user_id,
            )
        )

        return self.db.scalar(statement)

    def mark_update_read(
        self,
        item: ResearchUpdateItem,
        *,
        is_read: bool,
    ) -> ResearchUpdateItem:
        item.is_read = is_read
        self.db.commit()
        self.db.refresh(item)
        return item
