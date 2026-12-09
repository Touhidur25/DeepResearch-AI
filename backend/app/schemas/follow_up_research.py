
import uuid
from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.schemas.research_task import (
    ResearchDepth,
    ResearchLanguage,
    ResearchMode,
    ResearchTaskStatus,
)


class FollowUpResearchCreate(BaseModel):
    question: str = Field(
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

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 5:
            raise ValueError(
                "Follow-up question must contain at least 5 characters."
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


class FollowUpResearchResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    original_task_id: uuid.UUID
    follow_up_task_id: uuid.UUID
    question: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FollowUpResearchTaskResponse(BaseModel):
    follow_up: FollowUpResearchResponse
    task_id: uuid.UUID
    status: ResearchTaskStatus


class FollowUpResearchListItem(BaseModel):
    id: uuid.UUID
    original_task_id: uuid.UUID
    follow_up_task_id: uuid.UUID
    question: str
    created_at: datetime
    status: ResearchTaskStatus
