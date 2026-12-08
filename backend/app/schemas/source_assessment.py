
from typing import Literal

from pydantic import BaseModel, Field


SourceCategory = Literal[
    "academic_paper",
    "official_documentation",
    "research_organization",
    "news",
    "technical_blog",
    "company_website",
    "community_forum",
    "general_website",
    "unknown",
]


class SourceAssessment(BaseModel):
    """
    AI assessment of one research source.
    """

    source_id: str = Field(
        description="Exact source identifier provided in the input."
    )

    category: SourceCategory = Field(
        description="The most appropriate source category."
    )

    publisher_type: str = Field(
        description="Brief description of the publisher or website type."
    )

    relevance_score: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "How relevant the source content is to the research topic."
        ),
    )

    authority_score: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "How much authority the publisher appears to have "
            "in the subject area, based on available evidence."
        ),
    )

    content_quality_score: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Quality, clarity, depth and completeness of the content."
        ),
    )

    evidence_quality_score: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Quality of citations, references, data and supporting evidence."
        ),
    )

    assessment_reasons: list[str] = Field(
        min_length=1,
        max_length=6,
        description=(
            "Specific reasons supporting the assessment."
        ),
    )

    limitations: list[str] = Field(
        max_length=6,
        description=(
            "Missing evidence, possible bias or other limitations. "
            "Return an empty list if no clear limitation is identified."
        ),
    )


class SourceAssessmentBatch(BaseModel):
    """
    Structured assessment results for multiple sources.
    """

    assessments: list[SourceAssessment] = Field(
        description=(
            "An assessment for every source in the provided input. "
            "Preserve the exact source_id values."
        ),
    )
