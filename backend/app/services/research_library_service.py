
import uuid
from datetime import datetime
from typing import Literal

from app.repositories.research_library_repository import (
    ResearchLibraryRepository,
)
from app.schemas.research_library import (
    ResearchLibraryDeleteResponse,
    ResearchLibraryDetail,
    ResearchLibraryItem,
    ResearchLibraryListResponse,
    ResearchLibrarySaveResponse,
)


class ResearchLibraryService:
    """
    Business logic for a user's saved research library.
    """

    def __init__(self, db):
        self.repository = ResearchLibraryRepository(db)

    @staticmethod
    def _build_item(row: tuple) -> ResearchLibraryItem:
        library_item, task, project, result = row

        return ResearchLibraryItem(
            id=library_item.id,
            task_id=task.id,
            project_id=project.id,
            project_title=project.title,
            topic=task.topic,
            depth=task.depth,
            mode=task.mode,
            output_language=task.output_language,
            status=task.status,
            progress=task.progress,
            saved_at=library_item.created_at,
            research_completed_at=task.updated_at,
            result_created_at=result.created_at,
        )

    @staticmethod
    def _build_detail(row: tuple) -> ResearchLibraryDetail:
        library_item, task, project, result = row

        item = ResearchLibraryService._build_item(row)

        return ResearchLibraryDetail(
            **item.model_dump(),
            additional_instructions=task.additional_instructions,
            result_updated_at=result.updated_at,
            result=result.result,
        )

    def save_research(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchLibrarySaveResponse:
        existing = self.repository.get_item_by_task(
            task_id=task_id,
            user_id=user_id,
        )

        if existing is not None:
            raise ValueError(
                "This research is already saved in your library."
            )

        row = self.repository.get_task_for_save(
            task_id=task_id,
            user_id=user_id,
        )

        if row is None:
            raise LookupError(
                "Completed research with a saved result was not found."
            )

        task, project, result = row

        if task.status != "completed":
            raise ValueError(
                "Only completed research can be saved to the library."
            )

        if not isinstance(result.result, dict):
            raise ValueError(
                "Research result has an invalid format."
            )

        if not result.result:
            raise ValueError(
                "Research result is empty and cannot be saved."
            )

        library_item = self.repository.create_item(
            user_id=user_id,
            task_id=task_id,
        )

        item_row = (
            library_item,
            task,
            project,
            result,
        )

        return ResearchLibrarySaveResponse(
            message="Research saved to your library successfully.",
            item=self._build_item(item_row),
        )

    def list_library(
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
    ) -> ResearchLibraryListResponse:
        if date_from and date_to and date_from > date_to:
            raise ValueError(
                "date_from must be earlier than or equal to date_to."
            )

        rows, total = self.repository.list_items(
            user_id=user_id,
            query=query,
            project_id=project_id,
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

        return ResearchLibraryListResponse(
            total=total,
            offset=offset,
            limit=limit,
            has_more=(offset + len(items)) < total,
            items=items,
        )

    def get_library_detail(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchLibraryDetail:
        row = self.repository.get_item_detail(
            task_id=task_id,
            user_id=user_id,
        )

        if row is None:
            raise LookupError(
                "Research library item not found."
            )

        return self._build_detail(row)

    def remove_research(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchLibraryDeleteResponse:
        item = self.repository.get_item_by_task(
            task_id=task_id,
            user_id=user_id,
        )

        if item is None:
            raise LookupError(
                "Research library item not found."
            )

        self.repository.delete_item(item)

        return ResearchLibraryDeleteResponse(
            message="Research removed from your library successfully.",
            task_id=task_id,
        )
