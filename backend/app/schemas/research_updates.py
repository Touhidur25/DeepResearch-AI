
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ResearchUpdateMonitorCreate(BaseModel):
    interval_hours: int = Field(default=24, ge=1, le=168)


class ResearchUpdateMonitorUpdate(BaseModel):
    interval_hours: int | None = Field(default=None, ge=1, le=168)
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if (
            self.interval_hours is None
            and self.is_active is None
        ):
            raise ValueError(
                "At least one field must be provided."
            )

        return self


class ResearchUpdateMonitorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    library_item_id: uuid.UUID
    task_id: uuid.UUID
    project_id: uuid.UUID
    project_title: str
    topic: str
    interval_hours: int
    is_active: bool
    last_checked_at: datetime | None
    next_check_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ResearchUpdateMonitorListResponse(BaseModel):
    total: int
    offset: int
    limit: int
    has_more: bool
    items: list[ResearchUpdateMonitorResponse]


class ResearchUpdateItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    monitor_id: uuid.UUID
    title: str
    url: str
    content: str | None
    score: float | None
    published_date: str | None
    is_read: bool
    detected_at: datetime


class ResearchUpdateItemListResponse(BaseModel):
    total: int
    offset: int
    limit: int
    has_more: bool
    items: list[ResearchUpdateItemResponse]


class ResearchUpdateMonitorDeleteResponse(BaseModel):
    message: str
    library_item_id: uuid.UUID


class ResearchUpdateReadResponse(BaseModel):
    message: str
    update_id: uuid.UUID


ResearchUpdateSortOrder = Literal["asc", "desc"]
