
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


EvidenceStrength = Literal[
    "strong",
    "moderate",
    "limited",
    "insufficient",
]


class ProsConsEvidence(BaseModel):
    """Evidence supporting a positive or negative point."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(
        min_length=1,
        max_length=128,
    )

    quote: str = Field(
        min_length=10,
        max_length=1000,
    )


class ProsConsItem(BaseModel):
    """A single advantage or disadvantage."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(
        min_length=3,
        max_length=250,
    )

    explanation: str = Field(
        min_length=10,
        max_length=1500,
    )

    evidence_strength: EvidenceStrength = "insufficient"

    context: str = Field(
        default="",
        max_length=1000,
    )

    related_source_ids: list[str] = Field(
        default_factory=list,
        max_length=30,
    )

    evidence: list[ProsConsEvidence] = Field(
        default_factory=list,
        max_length=10,
    )


class ProsConsAnalysis(BaseModel):
    """Structured output of the Pros and Cons analysis agent."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(
        min_length=3,
        max_length=500,
    )

    pros: list[ProsConsItem] = Field(
        default_factory=list,
        max_length=20,
    )

    cons: list[ProsConsItem] = Field(
        default_factory=list,
        max_length=20,
    )

    limitations: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    overall_assessment: str = Field(
        default="",
        max_length=2000,
    )

    assessment_confidence: EvidenceStrength = "insufficient"
