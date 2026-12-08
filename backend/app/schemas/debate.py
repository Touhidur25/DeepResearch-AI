
from typing import Literal

from pydantic import BaseModel, Field


DebatePosition = Literal["pro", "con"]

DebateWinner = Literal["pro", "con", "tie"]


class DebateEvidence(BaseModel):
    source_id: str = Field(
        min_length=1,
        max_length=100,
    )

    quote: str = Field(
        min_length=10,
        max_length=500,
    )


class DebateArgument(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=200,
    )

    claim: str = Field(
        min_length=1,
        max_length=1000,
    )

    reasoning: str = Field(
        min_length=1,
        max_length=1500,
    )

    evidence: list[DebateEvidence] = Field(
        min_length=1,
        max_length=5,
    )


class DebateSideResult(BaseModel):
    position: DebatePosition

    overall_case: str = Field(
        min_length=1,
        max_length=2000,
    )

    arguments: list[DebateArgument] = Field(
        min_length=1,
        max_length=5,
    )

    strongest_argument: str = Field(
        min_length=1,
        max_length=1000,
    )

    potential_weaknesses: list[str] = Field(
        default_factory=list,
        max_length=5,
    )


class DebateRebuttalPoint(BaseModel):
    target_argument: str = Field(
        min_length=1,
        max_length=1000,
    )

    response: str = Field(
        min_length=1,
        max_length=1500,
    )

    evidence: list[DebateEvidence] = Field(
        min_length=1,
        max_length=5,
    )


class DebateRebuttalResult(BaseModel):
    pro_rebuttals: list[DebateRebuttalPoint] = Field(
        default_factory=list,
        max_length=5,
    )

    con_rebuttals: list[DebateRebuttalPoint] = Field(
        default_factory=list,
        max_length=5,
    )


class DebateJudgeResult(BaseModel):
    winner: DebateWinner

    pro_score: int = Field(
        ge=0,
        le=10,
    )

    con_score: int = Field(
        ge=0,
        le=10,
    )

    evaluation: str = Field(
        min_length=1,
        max_length=2500,
    )

    strongest_pro_argument: str = Field(
        min_length=1,
        max_length=1000,
    )

    strongest_con_argument: str = Field(
        min_length=1,
        max_length=1000,
    )

    key_deciding_factors: list[str] = Field(
        default_factory=list,
        max_length=8,
    )

    limitations: list[str] = Field(
        default_factory=list,
        max_length=8,
    )

    final_conclusion: str = Field(
        min_length=1,
        max_length=2000,
    )
