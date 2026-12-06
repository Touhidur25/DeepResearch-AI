
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ResearchTaskEventStatus = Literal[
    "pending",
    "queued",
    "running",
    "completed",
    "failed",
    "cancelled",
]


class ResearchTaskEventCreate(BaseModel):
    event_type: str = Field(min_length=2, max_length=50)

    status: ResearchTaskEventStatus | None = None

    message: str = Field(min_length=1, max_length=5000)

    progress: int | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    event_data: dict | None = None


class ResearchTaskEventResponse(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    event_type: str
    status: ResearchTaskEventStatus | None
    message: str
    progress: int | None
    event_data: dict | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
