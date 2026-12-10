import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.research_document import ResearchDocument
from app.repositories.research_document_repository import (
    ResearchDocumentRepository,
)
from app.schemas.document_analysis import (
    DocumentAnalysisContent,
    DocumentAnalysisResponse,
    DocumentFinding,
)
from app.prompts.document_analysis import (
    DOCUMENT_SEGMENT_ANALYSIS_SYSTEM_PROMPT,
    DOCUMENT_SEGMENT_ANALYSIS_USER_PROMPT,
    DOCUMENT_SYNTHESIS_SYSTEM_PROMPT,
    DOCUMENT_SYNTHESIS_USER_PROMPT,
)


logger = logging.getLogger(__name__)

DOCUMENT_ANALYSIS_VERSION = 1
ANALYSIS_CHUNK_SIZE = 18000
ANALYSIS_CHUNK_OVERLAP = 900
MAX_ANALYSIS_CHUNKS = 60
MINIMUM_EVIDENCE_LENGTH = 12


class ResearchDocumentAnalysisNotFoundError(Exception):
    """Raised when the document or its saved analysis cannot be found."""


class ResearchDocumentAnalysisValidationError(ValueError):
    """Raised when a document cannot be analyzed."""


class ResearchDocumentAnalysisService:
    """Generate and persist evidence-grounded analysis for uploaded documents."""

    def __init__(self, db: Session, llm: Any | None = None):
        self.db = db
        self.repository = ResearchDocumentRepository(db)
        self._llm = llm

    def _get_llm(self):
        if self._llm is not None:
            return self._llm

        api_key = settings.GROQ_API_KEY.strip()
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is not configured.")

        from langchain_groq import ChatGroq

        self._llm = ChatGroq(
            api_key=api_key,
            model=settings.GROQ_MODEL,
            temperature=0.1,
            max_retries=2,
        )
        return self._llm

    @staticmethod
    def _normalize_text(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().casefold()

    @staticmethod
    def _split_text(text: str) -> tuple[list[str], bool]:
        normalized = (
            text.replace("\x00", "")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
            .strip()
        )
        if not normalized:
            return [], False

        chunks: list[str] = []
        start = 0
        length = len(normalized)

        while start < length and len(chunks) < MAX_ANALYSIS_CHUNKS:
            end = min(start + ANALYSIS_CHUNK_SIZE, length)

            if end < length:
                minimum_boundary = start + int(
                    ANALYSIS_CHUNK_SIZE * 0.65
                )
                boundary = normalized.rfind(
                    "\n\n",
                    minimum_boundary,
                    end,
                )
                if boundary > start:
                    end = boundary

            chunk = normalized[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= length:
                start = length
                break

            start = max(
                start + 1,
                end - ANALYSIS_CHUNK_OVERLAP,
            )

        return chunks, start < length and bool(chunks)

    def _invoke_structured(
        self,
        *,
        schema: type[DocumentAnalysisContent],
        system_prompt: str,
        user_prompt: str,
    ) -> DocumentAnalysisContent:
        structured_llm = self._get_llm().with_structured_output(
            schema,
            method="json_mode",
        )

        result = structured_llm.invoke(
            f"{system_prompt.strip()}\n\n{user_prompt.strip()}"
        )

        if isinstance(result, schema):
            return result

        if isinstance(result, dict):
            return schema.model_validate(result)

        if hasattr(result, "model_dump"):
            return schema.model_validate(result.model_dump())

        raise ValueError(
            "The document analysis model returned an invalid response."
        )

    def _analyze_segment(
        self,
        *,
        filename: str,
        segment: str,
        segment_number: int,
        segment_count: int,
    ) -> DocumentAnalysisContent:
        user_prompt = DOCUMENT_SEGMENT_ANALYSIS_USER_PROMPT.format(
            filename=filename,
            segment_number=segment_number,
            segment_count=segment_count,
            document_text=segment,
        )

        return self._invoke_structured(
            schema=DocumentAnalysisContent,
            system_prompt=DOCUMENT_SEGMENT_ANALYSIS_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

    def _synthesize(
        self,
        *,
        filename: str,
        segment_analyses: list[DocumentAnalysisContent],
    ) -> DocumentAnalysisContent:
        compact_analyses = [
            item.model_dump(mode="json")
            for item in segment_analyses
        ]

        user_prompt = DOCUMENT_SYNTHESIS_USER_PROMPT.format(
            filename=filename,
            segment_count=len(segment_analyses),
            segment_analyses=json.dumps(
                compact_analyses,
                ensure_ascii=False,
            ),
        )

        return self._invoke_structured(
            schema=DocumentAnalysisContent,
            system_prompt=DOCUMENT_SYNTHESIS_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

    def _validate_findings(
        self,
        findings: list[DocumentFinding],
        original_text: str,
    ) -> list[DocumentFinding]:
        normalized_source = self._normalize_text(original_text)
        validated: list[DocumentFinding] = []

        for finding in findings:
            valid_evidence = []

            for evidence in finding.evidence:
                quote = evidence.quote.strip()
                normalized_quote = self._normalize_text(quote)

                if (
                    len(normalized_quote) >= MINIMUM_EVIDENCE_LENGTH
                    and normalized_quote in normalized_source
                ):
                    valid_evidence.append(evidence)

            if valid_evidence:
                validated.append(
                    finding.model_copy(
                        update={"evidence": valid_evidence[:5]}
                    )
                )

        return validated

    def _validate_content(
        self,
        content: DocumentAnalysisContent,
        original_text: str,
    ) -> DocumentAnalysisContent:
        updates = {}

        for field_name in (
            "key_findings",
            "contributions",
            "limitations",
            "future_work",
        ):
            updates[field_name] = self._validate_findings(
                getattr(content, field_name),
                original_text,
            )

        return content.model_copy(update=updates)

    def _build_response(
        self,
        document: ResearchDocument,
        *,
        cached: bool,
    ) -> DocumentAnalysisResponse:
        if not document.analysis or not document.analysis_generated_at:
            raise ResearchDocumentAnalysisNotFoundError(
                "This document has not been analyzed yet."
            )

        content = DocumentAnalysisContent.model_validate(
            document.analysis
        )

        return DocumentAnalysisResponse(
            document_id=document.id,
            project_id=document.project_id,
            filename=document.original_filename,
            content_sha256=document.sha256,
            analysis_version=document.analysis_version,
            model_name=document.analysis_model or settings.GROQ_MODEL,
            analyzed_at=document.analysis_generated_at,
            cached=cached,
            result=content,
        )

    def analyze_document(
        self,
        *,
        document_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        force_refresh: bool = False,
    ) -> DocumentAnalysisResponse:
        document = self.repository.get_by_id(
            document_id=document_id,
            project_id=project_id,
            user_id=user_id,
        )

        if document is None:
            raise ResearchDocumentAnalysisNotFoundError(
                "Research document not found."
            )

        if (
            not isinstance(document.extracted_text, str)
            or not document.extracted_text.strip()
        ):
            raise ResearchDocumentAnalysisValidationError(
                "No extractable text was found in this document. "
                "Scanned documents require OCR before analysis."
            )

        if (
            not force_refresh
            and document.analysis
            and document.analysis_version == DOCUMENT_ANALYSIS_VERSION
            and document.analysis_source_sha256 == document.sha256
            and document.analysis_generated_at is not None
        ):
            return self._build_response(document, cached=True)

        chunks, truncated = self._split_text(document.extracted_text)

        if not chunks:
            raise ResearchDocumentAnalysisValidationError(
                "The uploaded document does not contain analyzable text."
            )

        try:
            segment_analyses = [
                self._analyze_segment(
                    filename=document.original_filename,
                    segment=chunk,
                    segment_number=index,
                    segment_count=len(chunks),
                )
                for index, chunk in enumerate(chunks, start=1)
            ]

            result = self._synthesize(
                filename=document.original_filename,
                segment_analyses=segment_analyses,
            )

            result = self._validate_content(
                result,
                document.extracted_text,
            )

            if not result.executive_summary.strip():
                summaries = [
                    item.executive_summary.strip()
                    for item in segment_analyses
                    if item.executive_summary.strip()
                ]

                if summaries:
                    result = result.model_copy(
                        update={
                            "executive_summary": " ".join(summaries)[:8000]
                        }
                    )

            if truncated:
                result = result.model_copy(
                    update={
                        "analysis_limitations": [
                            *result.analysis_limitations,
                            (
                                "The document exceeded the configured "
                                "analysis limit; only the first 60 text "
                                "segments were analyzed."
                            ),
                        ][:20]
                    }
                )

            analyzed_at = datetime.now(timezone.utc)
            model_name = settings.GROQ_MODEL

            self.repository.update_analysis(
                document=document,
                analysis=result.model_dump(mode="json"),
                analysis_model=model_name,
                analysis_version=DOCUMENT_ANALYSIS_VERSION,
                analysis_source_sha256=document.sha256,
                analysis_generated_at=analyzed_at,
            )

            logger.info(
                "Analyzed uploaded document %s using %s segments",
                document.id,
                len(chunks),
            )

            return self._build_response(
                document,
                cached=False,
            )

        except Exception:
            self.db.rollback()

            logger.exception(
                "Uploaded document analysis failed for document %s",
                document.id,
            )
            raise

    def get_analysis(
        self,
        *,
        document_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> DocumentAnalysisResponse:
        document = self.repository.get_by_id(
            document_id=document_id,
            project_id=project_id,
            user_id=user_id,
        )

        if document is None:
            raise ResearchDocumentAnalysisNotFoundError(
                "Research document not found."
            )

        return self._build_response(
            document,
            cached=True,
        )

    def get_analysis_status(
        self,
        *,
        document_id: uuid.UUID,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> dict[str, Any]:
        document = self.repository.get_by_id(
            document_id=document_id,
            project_id=project_id,
            user_id=user_id,
        )

        if document is None:
            raise ResearchDocumentAnalysisNotFoundError(
                "Research document not found."
            )

        return {
            "document_id": document.id,
            "analyzed": bool(document.analysis),
            "analyzed_at": document.analysis_generated_at,
            "analysis_version": (
                document.analysis_version if document.analysis else None
            ),
        }