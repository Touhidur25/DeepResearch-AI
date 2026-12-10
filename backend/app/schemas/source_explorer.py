
from pydantic import BaseModel, Field


class SourceExplorerItem(BaseModel):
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

    summary: str | None = None
    extracted_content_available: bool = False

    findings_count: int = 0
    evidence_count: int = 0
    citation_count: int = 0


class SourceExplorerDetail(SourceExplorerItem):
    assessment_reasons: list[str] = Field(default_factory=list)
    source_limitations: list[str] = Field(default_factory=list)


class SourceExplorerListResponse(BaseModel):
    task_id: str
    total: int
    offset: int
    limit: int
    has_more: bool
    sources: list[SourceExplorerItem] = Field(default_factory=list)


class SourceExplorerFinding(BaseModel):
    finding_index: int
    finding: str
    explanation: str = ""
    confidence: str | None = None
    verification_status: str | None = None
    verification_explanation: str | None = None

    supporting_source_ids: list[str] = Field(default_factory=list)
    verified_source_ids: list[str] = Field(default_factory=list)
    unsupported_source_ids: list[str] = Field(default_factory=list)

    quote: str
    evidence_status: str


class SourceExplorerFindingsResponse(BaseModel):
    task_id: str
    source_id: str
    total: int
    findings: list[SourceExplorerFinding] = Field(default_factory=list)


class SourceExplorerContentResponse(BaseModel):
    task_id: str
    source_id: str
    title: str | None = None
    url: str | None = None
    summary: str | None = None
    extracted_content: str | None = None
    content_available: bool = False
