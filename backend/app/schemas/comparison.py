
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ComparisonEvidenceStrength = Literal[
    "strong",
    "moderate",
    "limited",
    "insufficient",
]


class ComparisonEvidence(BaseModel):
    """Evidence supporting a comparison assessment."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(
        min_length=1,
        max_length=128,
    )

    quote: str = Field(
        min_length=10,
        max_length=1000,
    )


class ComparisonSubject(BaseModel):
    """An entity included in the comparison."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=2,
        max_length=250,
    )

    description: str = Field(
        default="",
        max_length=1000,
    )

    related_source_ids: list[str] = Field(
        default_factory=list,
        max_length=30,
    )


class ComparisonEvaluation(BaseModel):
    """Assessment of one subject under a comparison criterion."""

    model_config = ConfigDict(extra="forbid")

    subject_name: str = Field(
        min_length=2,
        max_length=250,
    )

    assessment: str = Field(
        min_length=10,
        max_length=1500,
    )

    evidence_strength: ComparisonEvidenceStrength = "insufficient"

    context: str = Field(
        default="",
        max_length=1000,
    )

    related_source_ids: list[str] = Field(
        default_factory=list,
        max_length=30,
    )

    evidence: list[ComparisonEvidence] = Field(
        default_factory=list,
        max_length=10,
    )


class ComparisonCriterion(BaseModel):
    """A criterion used to compare multiple subjects."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=2,
        max_length=250,
    )

    description: str = Field(
        default="",
        max_length=1000,
    )

    evaluations: list[ComparisonEvaluation] = Field(
        default_factory=list,
        max_length=10,
    )


class ComparisonScenario(BaseModel):
    """A scenario describing which subjects may be suitable."""

    model_config = ConfigDict(extra="forbid")

    scenario: str = Field(
        min_length=5,
        max_length=500,
    )

    suitable_subjects: list[str] = Field(
        default_factory=list,
        max_length=10,
    )

    rationale: str = Field(
        min_length=10,
        max_length=1500,
    )

    related_source_ids: list[str] = Field(
        default_factory=list,
        max_length=30,
    )

    evidence: list[ComparisonEvidence] = Field(
        default_factory=list,
        max_length=10,
    )


class ComparisonAnalysis(BaseModel):
    """Structured output of the Comparison Engine."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(
        min_length=3,
        max_length=500,
    )

    subjects: list[ComparisonSubject] = Field(
        default_factory=list,
        max_length=10,
    )

    criteria: list[ComparisonCriterion] = Field(
        default_factory=list,
        max_length=20,
    )

    overall_comparison: str = Field(
        default="",
        max_length=3000,
    )

    best_fit_scenarios: list[ComparisonScenario] = Field(
        default_factory=list,
        max_length=10,
    )

    limitations: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    comparison_confidence: ComparisonEvidenceStrength = "insufficient"
