
from pydantic import BaseModel, Field, field_validator


class ResearchRAGQuery(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=2000,
    )

    top_k: int = Field(
        default=8,
        ge=1,
        le=15,
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 3:
            raise ValueError(
                "Question must contain at least 3 characters."
            )

        return value


class ResearchRAGCitation(BaseModel):
    chunk_id: str
    source_id: str
    title: str | None = None
    url: str | None = None
    quote: str
    similarity: float = Field(ge=0.0, le=1.0)


class ResearchRAGResponse(BaseModel):
    task_id: str
    question: str
    answer: str
    sufficient_evidence: bool
    citations: list[ResearchRAGCitation] = Field(
        default_factory=list
    )
    limitations: list[str] = Field(
        default_factory=list
    )
    retrieved_chunk_count: int = 0
