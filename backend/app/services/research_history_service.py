
import uuid
from datetime import datetime
from typing import Literal

from app.repositories.research_history_repository import (
    ResearchHistoryRepository,
)
from app.schemas.research_history import (
    ResearchHistoryDetail,
    ResearchHistoryItem,
    ResearchHistoryListResponse,
)


class ResearchHistoryService:
    """
    Business logic for user-wide research history.
    """

    def __init__(self, db):
        self.repository = ResearchHistoryRepository(db)

    @staticmethod
    def _build_item(row: tuple) -> ResearchHistoryItem:
        task, project, result = row

        return ResearchHistoryItem(
            id=task.id,
            project_id=project.id,
            project_title=project.title,
            topic=task.topic,
            depth=task.depth,
            mode=task.mode,
            output_language=task.output_language,
            max_sources=task.max_sources,
            status=task.status,
            progress=task.progress,
            created_at=task.created_at,
            updated_at=task.updated_at,
            result_available=result is not None,
            result_created_at=(
                result.created_at if result is not None else None
            ),
        )

    @staticmethod
    def _build_detail(row: tuple) -> ResearchHistoryDetail:
        task, project, result = row

        return ResearchHistoryDetail(
            id=task.id,
            project_id=project.id,
            project_title=project.title,
            topic=task.topic,
            depth=task.depth,
            mode=task.mode,
            output_language=task.output_language,
            max_sources=task.max_sources,
            additional_instructions=task.additional_instructions,
            status=task.status,
            progress=task.progress,
            created_at=task.created_at,
            updated_at=task.updated_at,
            result_available=result is not None,
            result_created_at=(
                result.created_at if result is not None else None
            ),
            result_updated_at=(
                result.updated_at if result is not None else None
            ),
            result=(
                result.result if result is not None else None
            ),
        )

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
    ) -> ResearchHistoryListResponse:
        if date_from and date_to and date_from > date_to:
            raise ValueError(
                "date_from must be earlier than or equal to date_to."
            )

        rows, total = self.repository.list_history(
            user_id,
            query=query,
            status=status,
            mode=mode,
            depth=depth,
            date_from=date_from,
            date_to=date_to,
            sort_order=sort_order,
            offset=offset,
            limit=limit,
        )

        items = [
            self._build_item(row)
            for row in rows
        ]

        return ResearchHistoryListResponse(
            total=total,
            offset=offset,
            limit=limit,
            has_more=(offset + len(items)) < total,
            items=items,
        )

    def get_history_detail(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchHistoryDetail:
        row = self.repository.get_history_detail(
            task_id=task_id,
            user_id=user_id,
        )

        if row is None:
            raise LookupError("Research history item not found.")

        return self._build_detail(row)
