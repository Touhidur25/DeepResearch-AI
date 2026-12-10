
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResearchLibraryItem(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    project_id: uuid.UUID
    project_title: str
    topic: str
    depth: str
    mode: str
    output_language: str
    status: str
    progress: int
    saved_at: datetime
    research_completed_at: datetime
    result_created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResearchLibraryListResponse(BaseModel):
    total: int
    offset: int
    limit: int
    has_more: bool
    items: list[ResearchLibraryItem] = Field(
        default_factory=list
    )


class ResearchLibraryDetail(ResearchLibraryItem):
    additional_instructions: str | None = None
    result_updated_at: datetime
    result: dict[str, Any]


class ResearchLibrarySaveResponse(BaseModel):
    message: str
    item: ResearchLibraryItem


class ResearchLibraryDeleteResponse(BaseModel):
    message: str
    task_id: uuid.UUID
