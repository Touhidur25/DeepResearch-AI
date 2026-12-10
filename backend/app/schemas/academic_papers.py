
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


AcademicProvider = Literal[
    "arxiv",
    "crossref",
    "semantic_scholar",
]


class AcademicPaperSearchRequest(BaseModel):
    query: str | None = Field(
        default=None,
        min_length=3,
        max_length=500,
    )

    from_year: int | None = Field(
        default=None,
        ge=1900,
        le=2100,
    )

    to_year: int | None = Field(
        default=None,
        ge=1900,
        le=2100,
    )

    providers: list[AcademicProvider] = Field(
        default_factory=lambda: [
            "arxiv",
            "crossref",
            "semantic_scholar",
        ],
        min_length=1,
        max_length=3,
    )

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10000)

    @field_validator("query")
    @classmethod
    def clean_query(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if len(value) < 3:
            raise ValueError(
                "Search query must contain at least 3 characters."
            )

        return value

    @model_validator(mode="after")
    def validate_year_range(self):
        if (
            self.from_year is not None
            and self.to_year is not None
            and self.from_year > self.to_year
        ):
            raise ValueError(
                "from_year cannot be greater than to_year."
            )

        return self


class AcademicPaperSearchResponse(BaseModel):
    query: str
    items: list[dict[str, Any]]
    total: int
    offset: int
    limit: int
    has_more: bool
    providers_requested: list[str]
    providers_succeeded: list[str]
    provider_errors: dict[str, str]
