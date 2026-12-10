
from typing import Literal

from pydantic import BaseModel, Field


CitationValidationStatus = Literal[
    "verified",
    "source_missing",
    "quote_missing",
    "quote_not_found",
]


class CitationClaimReference(BaseModel):
    finding_index: int
    finding: str
    explanation: str = ""
    confidence: str | None = None
    verification_status: str | None = None
    verification_explanation: str | None = None
    supporting_source_ids: list[str] = Field(
        default_factory=list,
    )
    verified_source_ids: list[str] = Field(
        default_factory=list,
    )
    unsupported_source_ids: list[str] = Field(
        default_factory=list,
    )
    quote: str
    evidence_status: CitationValidationStatus


class CitationExplorerItem(BaseModel):
    citation_id: str
    source_id: str
    title: str | None = None
    url: str | None = None
    author: str | None = None
    publisher: str | None = None
    published_at: str | None = None
    retrieved_at: str | None = None
    source_category: str | None = None
    publisher_type: str | None = None
    credibility_score: float | None = None
    relevance_score: float | None = None
    authority_score: float | None = None
    content_quality_score: float | None = None
    evidence_quality_score: float | None = None
    quote: str
    validation_status: CitationValidationStatus
    claims_count: int = 0


class CitationExplorerDetail(CitationExplorerItem):
    extracted_content_available: bool = False
    assessment_reasons: list[str] = Field(
        default_factory=list,
    )
    source_limitations: list[str] = Field(
        default_factory=list,
    )
    claims: list[CitationClaimReference] = Field(
        default_factory=list,
    )


class CitationExplorerListResponse(BaseModel):
    task_id: str
    total: int
    citations: list[CitationExplorerItem] = Field(
        default_factory=list,
    )


class CitationExplorerEvidenceResponse(BaseModel):
    task_id: str
    citation_id: str
    source_id: str
    quote: str
    validation_status: CitationValidationStatus
    is_valid: bool
    extracted_content_available: bool
    source_title: str | None = None
    source_url: str | None = None


class CitationExplorerClaimsResponse(BaseModel):
    task_id: str
    total: int
    claims: list[CitationClaimReference] = Field(
        default_factory=list,
    )
