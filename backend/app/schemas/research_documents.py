
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ResearchDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size: int
    page_count: int
    sha256: str
    created_at: datetime
    updated_at: datetime


class ResearchDocumentDetail(ResearchDocumentResponse):
    extracted_text: str


class ResearchDocumentListResponse(BaseModel):
    items: list[ResearchDocumentResponse]
    total: int
    offset: int
    limit: int


class ResearchDocumentDeleteResponse(BaseModel):
    message: str
    document_id: uuid.UUID
