
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


GapCertainty = Literal[
    "observed_in_available_sources",
    "possible_gap",
]


class GapEvidence(BaseModel):
    """Evidence supporting a potential research gap."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1, max_length=128)
    quote: str = Field(min_length=10, max_length=1000)


class UnansweredResearchQuestion(BaseModel):
    """A research question not adequately answered by available sources."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=5, max_length=500)
    reason: str = Field(min_length=5, max_length=1200)

    certainty: GapCertainty = "possible_gap"

    related_source_ids: list[str] = Field(
        default_factory=list,
        max_length=30,
    )

    evidence: list[GapEvidence] = Field(
        default_factory=list,
        max_length=10,
    )


class ResearchGapItem(BaseModel):
    """A general research gap identified from the available sources."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=250)
    description: str = Field(min_length=10, max_length=1500)
    reason: str = Field(min_length=5, max_length=1200)

    certainty: GapCertainty = "possible_gap"

    related_source_ids: list[str] = Field(
        default_factory=list,
        max_length=30,
    )

    evidence: list[GapEvidence] = Field(
        default_factory=list,
        max_length=10,
    )


class FutureResearchRecommendation(BaseModel):
    """A recommendation for future research."""

    model_config = ConfigDict(extra="forbid")

    recommendation: str = Field(min_length=10, max_length=1200)
    rationale: str = Field(min_length=5, max_length=1200)

    related_gap_titles: list[str] = Field(
        default_factory=list,
        max_length=20,
    )


class ResearchGapAnalysis(BaseModel):
    """Structured output of the Research Gap Detection agent."""

    model_config = ConfigDict(extra="forbid")

    unanswered_questions: list[UnansweredResearchQuestion] = Field(
        default_factory=list,
        max_length=20,
    )

    evidence_gaps: list[ResearchGapItem] = Field(
        default_factory=list,
        max_length=20,
    )

    understudied_areas: list[ResearchGapItem] = Field(
        default_factory=list,
        max_length=20,
    )

    methodological_gaps: list[ResearchGapItem] = Field(
        default_factory=list,
        max_length=20,
    )

    future_research_recommendations: list[
        FutureResearchRecommendation
    ] = Field(
        default_factory=list,
        max_length=20,
    )
