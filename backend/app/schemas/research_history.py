
import uuid
from datetime import datetime
from typing import Literal, Any

from pydantic import BaseModel, ConfigDict, Field


ResearchHistoryStatus = Literal[
    "pending",
    "queued",
    "running",
    "completed",
    "failed",
    "cancelled",
]

ResearchHistoryMode = Literal["quick", "deep"]

ResearchHistoryDepth = Literal[
    "beginner",
    "intermediate",
    "advanced",
    "expert",
]


class ResearchHistoryItem(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    project_title: str
    topic: str
    depth: ResearchHistoryDepth
    mode: ResearchHistoryMode
    output_language: Literal["english", "bangla"]
    max_sources: int
    status: ResearchHistoryStatus
    progress: int
    created_at: datetime
    updated_at: datetime
    result_available: bool
    result_created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ResearchHistoryListResponse(BaseModel):
    total: int
    offset: int
    limit: int
    has_more: bool
    items: list[ResearchHistoryItem] = Field(
        default_factory=list
    )


class ResearchHistoryDetail(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    project_title: str
    topic: str
    depth: ResearchHistoryDepth
    mode: ResearchHistoryMode
    output_language: Literal["english", "bangla"]
    max_sources: int
    additional_instructions: str | None = None
    status: ResearchHistoryStatus
    progress: int
    created_at: datetime
    updated_at: datetime
    result_available: bool
    result_created_at: datetime | None = None
    result_updated_at: datetime | None = None
    result: dict[str, Any] | None = None

    model_config = ConfigDict(from_attributes=True)
