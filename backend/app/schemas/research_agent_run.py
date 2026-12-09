
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ResearchAgentRunStatus = Literal[
    "running",
    "completed",
    "failed",
    "skipped",
]


class ResearchAgentRunResponse(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID

    agent_name: str
    agent_role: str
    execution_type: str

    status: ResearchAgentRunStatus
    current_activity: str | None

    input_summary: str | None
    output_summary: str | None

    error_message: str | None
    error_type: str | None

    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None

    started_at: datetime
    completed_at: datetime | None
    duration_ms: int | None

    run_metadata: dict | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResearchAgentRunListResponse(BaseModel):
    task_id: uuid.UUID
    total: int
    runs: list[ResearchAgentRunResponse]


class ResearchAgentRunUpdate(BaseModel):
    status: ResearchAgentRunStatus
    current_activity: str | None = Field(
        default=None,
        max_length=500,
    )
    output_summary: str | None = None
    error_message: str | None = None
    error_type: str | None = Field(
        default=None,
        max_length=200,
    )
    prompt_tokens: int | None = Field(
        default=None,
        ge=0,
    )
    completion_tokens: int | None = Field(
        default=None,
        ge=0,
    )
    total_tokens: int | None = Field(
        default=None,
        ge=0,
    )
    duration_ms: int | None = Field(
        default=None,
        ge=0,
    )
    run_metadata: dict | None = None
