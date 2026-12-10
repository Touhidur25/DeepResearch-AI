import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentEvidence(BaseModel):
    quote: str = Field(min_length=12, max_length=1200)


class DocumentFinding(BaseModel):
    finding: str = Field(min_length=3, max_length=1200)
    explanation: str = Field(default="", max_length=2500)
    evidence: list[DocumentEvidence] = Field(
        default_factory=list,
        max_length=8,
    )


class DocumentEntity(BaseModel):
    name: str = Field(min_length=1, max_length=250)
    entity_type: str = Field(default="concept", max_length=100)
    description: str = Field(default="", max_length=1000)


class DocumentSection(BaseModel):
    heading: str = Field(min_length=1, max_length=300)
    summary: str = Field(default="", max_length=1200)


class DocumentAnalysisContent(BaseModel):
    document_type: str = Field(default="unknown", max_length=120)
    language: str = Field(default="unknown", max_length=80)
    abstract: str = Field(default="", max_length=5000)
    executive_summary: str = Field(default="", max_length=8000)
    research_objective: str = Field(default="", max_length=4000)
    methodology: str = Field(default="", max_length=5000)
    study_design: str = Field(default="", max_length=2500)

    key_findings: list[DocumentFinding] = Field(
        default_factory=list,
        max_length=30,
    )
    contributions: list[DocumentFinding] = Field(
        default_factory=list,
        max_length=20,
    )
    limitations: list[DocumentFinding] = Field(
        default_factory=list,
        max_length=20,
    )
    future_work: list[DocumentFinding] = Field(
        default_factory=list,
        max_length=20,
    )

    research_questions: list[str] = Field(
        default_factory=list,
        max_length=20,
    )
    keywords: list[str] = Field(default_factory=list, max_length=40)
    entities: list[DocumentEntity] = Field(
        default_factory=list,
        max_length=40,
    )
    section_outline: list[DocumentSection] = Field(
        default_factory=list,
        max_length=40,
    )

    conclusion: str = Field(default="", max_length=5000)
    analysis_limitations: list[str] = Field(
        default_factory=list,
        max_length=20,
    )


class DocumentAnalysisRequest(BaseModel):
    force_refresh: bool = False


class DocumentAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    project_id: uuid.UUID
    filename: str
    content_sha256: str
    analysis_version: int
    model_name: str
    analyzed_at: datetime
    cached: bool = False
    result: DocumentAnalysisContent


class DocumentAnalysisStatusResponse(BaseModel):
    document_id: uuid.UUID
    analyzed: bool
    analyzed_at: datetime | None = None
    analysis_version: int | None = None