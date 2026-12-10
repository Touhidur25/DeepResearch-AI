
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


ConversationStatus = Literal["active", "archived"]
ConversationMessageRole = Literal["user", "assistant"]


class ResearchConversationCreate(BaseModel):
    title: str | None = Field(
        default=None,
        max_length=300,
    )

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None


class ResearchConversationUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        max_length=300,
    )

    status: ConversationStatus | None = None

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None


class ResearchConversationMessageCreate(BaseModel):
    question: str = Field(
        min_length=2,
        max_length=2000,
    )

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        normalized = value.strip()

        if len(normalized) < 2:
            raise ValueError("Question must contain at least 2 characters.")

        return normalized


class ResearchConversationMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    message_index: int
    role: ConversationMessageRole
    content: str
    citations: list[dict[str, Any]] | None = None
    message_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ResearchConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    task_id: UUID
    user_id: UUID
    title: str | None
    status: ConversationStatus
    conversation_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class ResearchConversationDetailResponse(
    ResearchConversationResponse
):
    messages: list[ResearchConversationMessageResponse] = Field(
        default_factory=list
    )


class ResearchConversationListResponse(BaseModel):
    total: int
    conversations: list[ResearchConversationResponse]


class ResearchConversationMessageListResponse(BaseModel):
    conversation_id: UUID
    total: int
    messages: list[ResearchConversationMessageResponse]


class ResearchConversationAskResponse(BaseModel):
    conversation_id: UUID
    user_message: ResearchConversationMessageResponse
    assistant_message: ResearchConversationMessageResponse
    answer: str
    citations: list[dict[str, Any]] = Field(default_factory=list)
    insufficient_evidence: bool = False
    limitations: list[str] = Field(default_factory=list)
