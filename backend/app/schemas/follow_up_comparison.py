
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


ConclusionStatus = Literal[
    "supported",
    "challenged",
    "refined",
    "inconclusive",
]


class FollowUpConclusionAssessment(BaseModel):
    original_conclusion: str = Field(
        min_length=1,
        max_length=2000,
    )
    status: ConclusionStatus
    explanation: str = Field(
        min_length=1,
        max_length=3000,
    )
    related_finding_indices: list[int] = Field(
        default_factory=list,
        max_length=20,
    )


class FollowUpComparisonResult(BaseModel):
    new_finding_indices: list[int] = Field(
        default_factory=list,
        max_length=50,
    )
    conclusion_assessments: list[
        FollowUpConclusionAssessment
    ] = Field(
        default_factory=list,
        max_length=30,
    )
    remaining_questions: list[str] = Field(
        default_factory=list,
        max_length=30,
    )
    overall_summary: str = Field(
        default="",
        max_length=5000,
    )
    limitations: list[str] = Field(
        default_factory=list,
        max_length=30,
    )


class FollowUpComparisonResponse(BaseModel):
    project_id: UUID
    original_task_id: UUID
    follow_up_task_id: UUID
    task_status: str

    comparison: dict[str, Any]

    comparison_completed: bool
    comparison_error: str = ""
