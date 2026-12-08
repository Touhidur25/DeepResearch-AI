
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


HypothesisType = Literal[
    "associative",
    "causal",
    "comparative",
    "predictive",
    "exploratory",
]

HypothesisEvidenceStatus = Literal[
    "supported",
    "contested",
    "mixed",
    "exploratory",
]

HypothesisConfidence = Literal[
    "high",
    "moderate",
    "low",
    "very_low",
    "insufficient",
]

TestabilityLevel = Literal[
    "high",
    "moderate",
    "low",
    "not_yet_assessable",
]


class HypothesisEvidence(BaseModel):
    """Exact source evidence associated with a hypothesis."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1, max_length=128)
    quote: str = Field(min_length=10, max_length=500)


class ResearchHypothesis(BaseModel):
    """A researchable hypothesis derived from available evidence."""

    model_config = ConfigDict(extra="forbid")

    hypothesis: str = Field(min_length=10, max_length=1000)

    hypothesis_type: HypothesisType

    rationale: str = Field(min_length=10, max_length=1500)

    supporting_evidence: list[HypothesisEvidence] = Field(
        default_factory=list,
        max_length=10,
    )

    contradicting_evidence: list[HypothesisEvidence] = Field(
        default_factory=list,
        max_length=10,
    )

    evidence_status: HypothesisEvidenceStatus = "exploratory"

    testability: TestabilityLevel = "not_yet_assessable"

    testability_explanation: str = Field(
        min_length=5,
        max_length=1200,
    )

    suggested_method: str = Field(
        min_length=5,
        max_length=1200,
    )

    required_data: list[str] = Field(
        default_factory=list,
        max_length=10,
    )

    confidence: HypothesisConfidence = "insufficient"

    limitations: list[str] = Field(
        default_factory=list,
        max_length=10,
    )


class HypothesisAnalysis(BaseModel):
    """Structured output of the Hypothesis Generator agent."""

    model_config = ConfigDict(extra="forbid")

    hypotheses: list[ResearchHypothesis] = Field(
        default_factory=list,
        max_length=12,
    )

    overall_assessment: str = Field(
        default=(
            "Insufficient information to assess the generated hypotheses."
        ),
        min_length=1,
        max_length=1500,
    )

    generation_limitations: list[str] = Field(
        default_factory=list,
        max_length=10,
    )
