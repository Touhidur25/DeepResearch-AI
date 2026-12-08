
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeEvidenceResponse(BaseModel):
    id: uuid.UUID
    source_id: str
    source_url: str | None
    source_title: str | None
    quote: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class KnowledgeGraphEntityBrief(BaseModel):
    id: uuid.UUID
    entity_type: str
    canonical_name: str

    model_config = ConfigDict(from_attributes=True)


class KnowledgeGraphEntityResponse(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    entity_type: str
    canonical_name: str
    normalized_name: str
    description: str | None
    aliases: list[str] = Field(default_factory=list)
    properties: dict = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    evidence: list[KnowledgeEvidenceResponse] = Field(
        default_factory=list
    )

    model_config = ConfigDict(from_attributes=True)


class KnowledgeGraphRelationshipResponse(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    source_entity_id: uuid.UUID
    target_entity_id: uuid.UUID
    relation_type: str
    description: str | None
    confidence: float
    properties: dict = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    source_entity: KnowledgeGraphEntityBrief
    target_entity: KnowledgeGraphEntityBrief
    evidence: list[KnowledgeEvidenceResponse] = Field(
        default_factory=list
    )

    model_config = ConfigDict(from_attributes=True)


class KnowledgeGraphEntityListResponse(BaseModel):
    items: list[KnowledgeGraphEntityResponse]
    total: int
    offset: int
    limit: int


class KnowledgeGraphRelationshipListResponse(BaseModel):
    items: list[KnowledgeGraphRelationshipResponse]
    total: int
    offset: int
    limit: int


class KnowledgeGraphOverviewResponse(BaseModel):
    task_id: uuid.UUID
    entity_count: int
    relationship_count: int
    entity_type_counts: dict[str, int]
    relationship_type_counts: dict[str, int]
