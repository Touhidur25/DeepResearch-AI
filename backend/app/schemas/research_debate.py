
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


DebateStatus = Literal[
    "pending",
    "running",
    "completed",
    "failed",
]


class ResearchDebateCreate(BaseModel):
    proposition: str = Field(
        min_length=5,
        max_length=1000,
    )

    focus: str | None = Field(
        default=None,
        max_length=2000,
    )

    @field_validator("proposition")
    @classmethod
    def validate_proposition(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 5:
            raise ValueError(
                "Debate proposition must contain at least 5 characters."
            )

        return value

    @field_validator("focus")
    @classmethod
    def validate_focus(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()

        return value or None


class ResearchDebateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    proposition: str
    focus: str | None
    status: DebateStatus
    result: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class ResearchDebateListResponse(BaseModel):
    items: list[ResearchDebateResponse]

    total: int

    offset: int

    limit: int
