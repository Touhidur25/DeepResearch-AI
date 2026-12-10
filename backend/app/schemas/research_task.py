
import uuid
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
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
    "queued",
    "running",
    "completed",
    "failed",
    "cancelled",
]


def _validate_custom_urls(value: list[str]) -> list[str]:
    if len(value) > 10:
        raise ValueError("A maximum of 10 custom URLs is allowed.")

    normalized_urls: list[str] = []
    seen: set[str] = set()

    for raw_url in value:
        if not isinstance(raw_url, str):
            raise ValueError("Every custom URL must be a string.")

        url = raw_url.strip()

        if not url:
            raise ValueError("Custom URLs cannot be empty.")

        if len(url) > 2048:
            raise ValueError(
                "Each custom URL must not exceed 2048 characters."
            )

        try:
            parsed = urlsplit(url)
        except ValueError as exc:
            raise ValueError("Invalid custom URL.") from exc

        if parsed.scheme.lower() not in {"http", "https"}:
            raise ValueError(
                "Custom URLs must use HTTP or HTTPS."
            )

        if not parsed.hostname:
            raise ValueError("Custom URL hostname is required.")

        if parsed.username is not None or parsed.password is not None:
            raise ValueError(
                "Custom URLs cannot contain credentials."
            )

        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Invalid custom URL port.") from exc

        if port is not None and port not in {80, 443}:
            raise ValueError(
                "Custom URLs may only use ports 80 and 443."
            )

        normalized = url.rstrip("/")

        if normalized not in seen:
            seen.add(normalized)
            normalized_urls.append(url)

    return normalized_urls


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

    custom_urls: list[str] = Field(
        default_factory=list,
        max_length=10,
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

    @field_validator("custom_urls")
    @classmethod
    def validate_urls(cls, value: list[str]) -> list[str]:
        return _validate_custom_urls(value)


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

    custom_urls: list[str] | None = Field(
        default=None,
        max_length=10,
    )

    @model_validator(mode="before")
    @classmethod
    def reject_null_required_fields(cls, data):
        if isinstance(data, dict):
            non_nullable_fields = (
                "topic",
                "depth",
                "mode",
                "output_language",
                "max_sources",
                "custom_urls",
            )

            for field in non_nullable_fields:
                if field in data and data[field] is None:
                    raise ValueError(
                        f"{field} cannot be null."
                    )

        return data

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

    @field_validator("custom_urls")
    @classmethod
    def validate_urls(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:
        if value is None:
            return None

        return _validate_custom_urls(value)


class ResearchTaskResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    topic: str
    depth: ResearchDepth
    mode: ResearchMode
    output_language: ResearchLanguage
    max_sources: int
    additional_instructions: str | None
    custom_urls: list[str] = Field(default_factory=list)
    status: ResearchTaskStatus
    progress: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
