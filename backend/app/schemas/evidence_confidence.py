
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ConfidenceLevel = Literal[
    "very_high",
    "high",
    "moderate",
    "low",
    "very_low",
    "insufficient",
]

EvidenceStrength = Literal[
    "strong",
    "moderate",
    "limited",
    "insufficient",
]

EvidenceAgreement = Literal[
    "consistent",
    "mixed",
    "conflicting",
    "unclear",
]


class EvidenceConfidenceInterpretation(BaseModel):
    """Qualitative interpretation of one finding's evidence."""

    model_config = ConfigDict(extra="forbid")

    finding_index: int = Field(
        ge=0,
        description="Zero-based index of the finding in the input.",
    )

    evidence_strength: EvidenceStrength

    agreement_level: EvidenceAgreement

    explanation: str = Field(
        default="Evidence interpretation was not provided.",
        min_length=1,
        max_length=1200,
    )

    limitations: list[str] = Field(
        default_factory=list,
        max_length=6,
    )


class EvidenceConfidenceInterpretationBatch(BaseModel):
    """Qualitative evidence interpretations for research findings."""

    model_config = ConfigDict(extra="forbid")

    assessments: list[EvidenceConfidenceInterpretation] = Field(
        default_factory=list,
        max_length=20,
    )
