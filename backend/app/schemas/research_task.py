
import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


ResearchDepth = Literal[
    "beginner",
    "intermediate",
    "advanced",
    "expert",
]

ResearchMode = Literal["quick", "deep"]

ResearchLanguage = Literal["english", "bangla"]

ResearchTaskStatus = Literal[
    "pending",
    "running",
    "completed",
    "failed",
    "cancelled",
]


class ResearchTaskCreate(BaseModel):
    topic: str = Field(min_length=5, max_length=500)

    depth: ResearchDepth = "intermediate"

    mode: ResearchMode = "deep"

    output_language: ResearchLanguage = "english"

    max_sources: int = Field(default=20, ge=1, le=100)

    additional_instructions: str | None = Field(
        default=None,
        max_length=5000,
    )

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 5:
            raise ValueError(
                "Research topic must contain at least 5 characters."
            )

        return value

    @field_validator("additional_instructions")
    @classmethod
    def validate_instructions(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()

        return value or None


class ResearchTaskUpdate(BaseModel):
    topic: str | None = Field(
        default=None,
        min_length=5,
        max_length=500,
    )

    depth: ResearchDepth | None = None

    mode: ResearchMode | None = None

    output_language: ResearchLanguage | None = None

    max_sources: int | None = Field(
        default=None,
        ge=1,
        le=100,
    )

    additional_instructions: str | None = Field(
        default=None,
        max_length=5000,
    )

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if len(value) < 5:
            raise ValueError(
                "Research topic must contain at least 5 characters."
            )

        return value

    @field_validator("additional_instructions")
    @classmethod
    def validate_instructions(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()

        return value or None


class ResearchTaskResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    topic: str
    depth: ResearchDepth
    mode: ResearchMode
    output_language: ResearchLanguage
    max_sources: int
    additional_instructions: str | None
    status: ResearchTaskStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
