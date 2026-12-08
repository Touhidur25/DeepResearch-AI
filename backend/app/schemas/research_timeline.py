
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


TimelineDatePrecision = Literal[
    "exact_date",
    "month",
    "year",
    "decade",
    "period",
]

TimelineEventType = Literal[
    "discovery",
    "development",
    "publication",
    "release",
    "milestone",
    "policy",
    "historical_event",
    "other",
]


class TimelineEvidence(BaseModel):
    """Evidence supporting a timeline event."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(
        min_length=1,
        max_length=100,
    )

    quote: str = Field(
        min_length=10,
        max_length=500,
    )


class ResearchTimelineEvent(BaseModel):
    """A chronological event supported by research sources."""

    model_config = ConfigDict(extra="forbid")

    event: str = Field(
        min_length=1,
        max_length=300,
    )

    description: str = Field(
        min_length=1,
        max_length=1000,
    )

    date_label: str = Field(
        min_length=1,
        max_length=100,
    )

    date_end: str | None = Field(
        default=None,
        max_length=100,
    )

    date_precision: TimelineDatePrecision

    event_type: TimelineEventType

    related_source_ids: list[str] = Field(
        min_length=1,
        max_length=10,
    )

    evidence: list[TimelineEvidence] = Field(
        min_length=1,
        max_length=10,
    )


class ResearchTimelineAnalysis(BaseModel):
    """Structured research timeline generated from source evidence."""

    model_config = ConfigDict(extra="forbid")

    events: list[ResearchTimelineEvent] = Field(
        default_factory=list,
        max_length=50,
    )

    limitations: list[str] = Field(
        default_factory=list,
        max_length=10,
    )
