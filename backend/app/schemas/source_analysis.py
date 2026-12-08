
from typing import Literal

from pydantic import BaseModel, Field, field_validator


ContradictionClassification = Literal[
    "direct_contradiction",
    "contextual_difference",
    "insufficient_evidence",
]


class SourceSummary(BaseModel):
    source_id: str

    summary: str = Field(
        min_length=1,
        max_length=1500,
    )

    key_points: list[str] = Field(
        min_length=1,
        max_length=8,
    )

    important_claims: list[str] = Field(
        max_length=8,
    )

    evidence_quotes: list[str] = Field(
        min_length=1,
    )

    limitations: list[str] = Field(
        max_length=5,
    )

    @field_validator("evidence_quotes", mode="before")
    @classmethod
    def limit_evidence_quotes(cls, value):
        if isinstance(value, list):
            return value[:8]

        return value


class FindingEvidence(BaseModel):
    source_id: str

    quote: str = Field(
        min_length=10,
        max_length=500,
    )


class ResearchFinding(BaseModel):
    finding: str = Field(
        min_length=1,
        max_length=1000,
    )

    explanation: str = Field(
        min_length=1,
        max_length=1500,
    )

    supporting_source_ids: list[str] = Field(
        min_length=1,
    )

    evidence: list[FindingEvidence] = Field(
        min_length=1,
        max_length=10,
    )

    confidence: Literal[
        "low",
        "medium",
        "high",
    ]


class ResearchContradiction(BaseModel):
    topic: str = Field(
        min_length=1,
        max_length=500,
    )

    classification: ContradictionClassification

    classification_reason: str = Field(
        min_length=1,
        max_length=1000,
    )

    position_a: str = Field(
        min_length=1,
        max_length=1000,
    )

    position_a_source_ids: list[str] = Field(
        min_length=1,
    )

    position_a_evidence: list[FindingEvidence] = Field(
        min_length=1,
        max_length=10,
    )

    position_b: str = Field(
        min_length=1,
        max_length=1000,
    )

    position_b_source_ids: list[str] = Field(
        min_length=1,
    )

    position_b_evidence: list[FindingEvidence] = Field(
        min_length=1,
        max_length=10,
    )

    explanation: str = Field(
        default=(
            "No detailed explanation was provided by the model. "
            "Review the classification reason and supporting evidence."
        ),
        min_length=1,
        max_length=1000,
    )


class CrossSourceAnalysis(BaseModel):
    findings: list[ResearchFinding] = Field(
        default_factory=list,
    )

    contradictions: list[ResearchContradiction] = Field(
        default_factory=list,
    )

    common_themes: list[str] = Field(
        default_factory=list,
    )

    research_observations: list[str] = Field(
        default_factory=list,
    )


class ContradictionAnalysis(BaseModel):
    contradictions: list[ResearchContradiction] = Field(
        default_factory=list,
    )
