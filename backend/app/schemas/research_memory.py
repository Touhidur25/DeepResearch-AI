
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


MemoryType = Literal[
    "finding",
    "conclusion",
    "context",
    "open_question",
]


class ResearchMemorySearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    limit: int = Field(default=8, ge=1, le=20)
    memory_type: MemoryType | None = None

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 3:
            raise ValueError("Query must contain at least 3 characters.")

        return value


class ResearchMemoryItem(BaseModel):
    id: UUID
    task_id: UUID
    memory_type: MemoryType
    content: str
    confidence: float = Field(ge=0.0, le=1.0)
    similarity: float = Field(ge=0.0, le=1.0)
    source_references: list[dict[str, Any]] = Field(
        default_factory=list
    )


class ResearchMemorySearchResponse(BaseModel):
    project_id: UUID
    query: str
    total: int
    memories: list[ResearchMemoryItem]
