
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


RecommendationImpact = Literal[
    "low",
    "moderate",
    "high",
]

RecommendationFeasibility = Literal[
    "low",
    "moderate",
    "high",
]

RecommendationPriority = Literal[
    "low",
    "moderate",
    "high",
    "critical",
]


class ResearchGapRecommendation(BaseModel):
    """An actionable research opportunity derived from identified gaps."""

    model_config = ConfigDict(extra="forbid")

    gap_title: str = Field(
        min_length=3,
        max_length=250,
    )

    opportunity: str = Field(
        min_length=10,
        max_length=1500,
    )

    research_questions: list[str] = Field(
        min_length=1,
        max_length=5,
    )

    linked_hypothesis_indices: list[int] = Field(
        default_factory=list,
        max_length=12,
    )

    suggested_methodology: str = Field(
        min_length=10,
        max_length=1500,
    )

    required_data: list[str] = Field(
        default_factory=list,
        max_length=10,
    )

    expected_contribution: str = Field(
        min_length=10,
        max_length=1200,
    )

    impact: RecommendationImpact

    feasibility: RecommendationFeasibility

    priority: RecommendationPriority

    priority_score: int = Field(
        ge=0,
        le=100,
    )

    limitations: list[str] = Field(
        default_factory=list,
        max_length=10,
    )


class GapRecommendationAnalysis(BaseModel):
    """Structured output of the research gap recommendation agent."""

    model_config = ConfigDict(extra="forbid")

    recommendations: list[ResearchGapRecommendation] = Field(
        default_factory=list,
        max_length=10,
    )

    overall_assessment: str = Field(
        default=(
            "Insufficient information to prioritize research opportunities."
        ),
        min_length=1,
        max_length=1500,
    )

    generation_limitations: list[str] = Field(
        default_factory=list,
        max_length=10,
    )
