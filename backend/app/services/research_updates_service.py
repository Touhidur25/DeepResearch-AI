
import uuid
from typing import Literal

from sqlalchemy.orm import Session

from app.repositories.research_updates_repository import (
    ResearchUpdatesRepository,
)
from app.schemas.research_updates import (
    ResearchUpdateItemListResponse,
    ResearchUpdateItemResponse,
    ResearchUpdateMonitorDeleteResponse,
    ResearchUpdateMonitorListResponse,
    ResearchUpdateMonitorResponse,
    ResearchUpdateReadResponse,
)


class ResearchUpdatesService:
    """
    Business logic for monitoring saved research and managing updates.
    """

    def __init__(self, db: Session):
        self.repository = ResearchUpdatesRepository(db)

    @staticmethod
    def _build_monitor_response(row: tuple) -> ResearchUpdateMonitorResponse:
        monitor, library_item, task, project = row

        return ResearchUpdateMonitorResponse(
            id=monitor.id,
            library_item_id=library_item.id,
            task_id=task.id,
            project_id=project.id,
            project_title=project.title,
            topic=task.topic,
            interval_hours=monitor.interval_hours,
            is_active=monitor.is_active,
            last_checked_at=monitor.last_checked_at,
            next_check_at=monitor.next_check_at,
            created_at=monitor.created_at,
            updated_at=monitor.updated_at,
        )

    @staticmethod
    def _build_update_response(
        item,
    ) -> ResearchUpdateItemResponse:
        return ResearchUpdateItemResponse.model_validate(item)

    def create_monitor(
        self,
        *,
        library_item_id: uuid.UUID,
        user_id: uuid.UUID,
        interval_hours: int = 24,
    ) -> ResearchUpdateMonitorResponse:
        library_row = self.repository.get_library_item(
            library_item_id=library_item_id,
            user_id=user_id,
        )

        if library_row is None:
            raise LookupError(
                "Saved research was not found."
            )

        existing = self.repository.get_monitor_by_library_item(
            library_item_id=library_item_id,
            user_id=user_id,
        )

        if existing is not None:
            raise ValueError(
                "An update monitor already exists for this research."
            )

        monitor = self.repository.create_monitor(
            library_item_id=library_item_id,
            interval_hours=interval_hours,
        )

        row = self.repository.get_monitor(
            monitor_id=monitor.id,
            user_id=user_id,
        )

        return self._build_monitor_response(row)

    def list_monitors(
        self,
        user_id: uuid.UUID,
        *,
        active_only: bool = False,
        offset: int = 0,
        limit: int = 20,
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> ResearchUpdateMonitorListResponse:
        rows, total = self.repository.list_monitors(
            user_id=user_id,
            active_only=active_only,
            offset=offset,
            limit=limit,
            sort_order=sort_order,
        )

        items = [
            self._build_monitor_response(row)
            for row in rows
        ]

        return ResearchUpdateMonitorListResponse(
            total=total,
            offset=offset,
            limit=limit,
            has_more=(offset + len(items)) < total,
            items=items,
        )

    def get_monitor(
        self,
        monitor_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchUpdateMonitorResponse:
        row = self.repository.get_monitor(
            monitor_id=monitor_id,
            user_id=user_id,
        )

        if row is None:
            raise LookupError(
                "Research update monitor not found."
            )

        return self._build_monitor_response(row)

    def update_monitor(
        self,
        monitor_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        interval_hours: int | None = None,
        is_active: bool | None = None,
    ) -> ResearchUpdateMonitorResponse:
        row = self.repository.get_monitor(
            monitor_id=monitor_id,
            user_id=user_id,
        )

        if row is None:
            raise LookupError(
                "Research update monitor not found."
            )

        monitor = row[0]

        updated = self.repository.update_monitor(
            monitor,
            interval_hours=interval_hours,
            is_active=is_active,
        )

        updated_row = self.repository.get_monitor(
            monitor_id=updated.id,
            user_id=user_id,
        )

        return self._build_monitor_response(updated_row)

    def delete_monitor(
        self,
        monitor_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchUpdateMonitorDeleteResponse:
        row = self.repository.get_monitor(
            monitor_id=monitor_id,
            user_id=user_id,
        )

        if row is None:
            raise LookupError(
                "Research update monitor not found."
            )

        library_item_id = row[1].id

        self.repository.delete_monitor(row[0])

        return ResearchUpdateMonitorDeleteResponse(
            message="Research update monitor deleted successfully.",
            library_item_id=library_item_id,
        )

    def list_updates(
        self,
        monitor_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        query: str | None = None,
        unread_only: bool = False,
        offset: int = 0,
        limit: int = 20,
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> ResearchUpdateItemListResponse:
        monitor = self.repository.get_monitor(
            monitor_id=monitor_id,
            user_id=user_id,
        )

        if monitor is None:
            raise LookupError(
                "Research update monitor not found."
            )

        rows, total = self.repository.list_updates(
            monitor_id=monitor_id,
            query=query,
            unread_only=unread_only,
            offset=offset,
            limit=limit,
            sort_order=sort_order,
        )

        items = [
            self._build_update_response(item)
            for item in rows
        ]

        return ResearchUpdateItemListResponse(
            total=total,
            offset=offset,
            limit=limit,
            has_more=(offset + len(items)) < total,
            items=items,
        )

    def mark_update_read(
        self,
        update_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        is_read: bool = True,
    ) -> ResearchUpdateReadResponse:
        item = self.repository.get_update_for_user(
            update_id=update_id,
            user_id=user_id,
        )

        if item is None:
            raise LookupError(
                "Research update item not found."
            )

        self.repository.mark_update_read(
            item,
            is_read=is_read,
        )

        return ResearchUpdateReadResponse(
            message=(
                "Research update marked as read."
                if is_read
                else "Research update marked as unread."
            ),
            update_id=update_id,
        )
