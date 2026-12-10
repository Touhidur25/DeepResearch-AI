import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import app.services.research_document_analysis_service as service_module
from app.schemas.document_analysis import (
    DocumentAnalysisContent,
    DocumentEvidence,
    DocumentFinding,
)
from app.services.research_document_analysis_service import (
    ResearchDocumentAnalysisNotFoundError,
    ResearchDocumentAnalysisService,
    ResearchDocumentAnalysisValidationError,
)


USER_ID = uuid.uuid4()
PROJECT_ID = uuid.uuid4()
DOCUMENT_ID = uuid.uuid4()

DOCUMENT_TEXT = (
    "This study evaluates a multilingual retrieval system. "
    "The proposed method improves retrieval accuracy by 12 percent. "
    "The evaluation used a dataset of 2,000 research questions."
)


class FakeStructuredLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def with_structured_output(self, schema, method):
        assert method == "json_mode"
        return self

    def invoke(self, prompt):
        self.calls.append(prompt)
        return self.responses.pop(0)


@pytest.fixture
def analysis_service(monkeypatch):
    document = SimpleNamespace(
        id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        original_filename="study.pdf",
        sha256="a" * 64,
        extracted_text=DOCUMENT_TEXT,
        analysis=None,
        analysis_model=None,
        analysis_version=0,
        analysis_source_sha256=None,
        analysis_generated_at=None,
    )

    repository = MagicMock()
    repository.get_by_id.return_value = document

    def save_analysis(**kwargs):
        for key, value in kwargs.items():
            if key != "document":
                setattr(document, key, value)

    repository.update_analysis.side_effect = save_analysis

    monkeypatch.setattr(
        service_module,
        "ResearchDocumentRepository",
        lambda db: repository,
    )

    db = MagicMock()

    return document, repository, db


def make_content(summary="A document summary."):
    finding = DocumentFinding(
        finding="The method improves retrieval accuracy.",
        explanation="The document reports a measured improvement.",
        evidence=[
            DocumentEvidence(
                quote=(
                    "The proposed method improves retrieval "
                    "accuracy by 12 percent."
                )
            )
        ],
    )

    return DocumentAnalysisContent(
        document_type="research paper",
        language="English",
        executive_summary=summary,
        research_objective=(
            "Evaluate a multilingual retrieval system."
        ),
        methodology="Dataset-based evaluation.",
        key_findings=[finding],
        contributions=[finding],
        limitations=[],
        future_work=[],
        keywords=["multilingual retrieval"],
    )


def test_split_text_returns_chunks_and_truncation_flag():
    text = "A" * (
        service_module.ANALYSIS_CHUNK_SIZE + 1000
    )

    chunks, truncated = (
        ResearchDocumentAnalysisService._split_text(text)
    )

    assert len(chunks) >= 1
    assert not truncated
    assert all(chunks)


def test_split_text_reports_truncation_when_chunk_limit_is_reached(
    monkeypatch,
):
    monkeypatch.setattr(
        service_module,
        "ANALYSIS_CHUNK_SIZE",
        100,
    )
    monkeypatch.setattr(
        service_module,
        "ANALYSIS_CHUNK_OVERLAP",
        10,
    )
    monkeypatch.setattr(
        service_module,
        "MAX_ANALYSIS_CHUNKS",
        2,
    )

    chunks, truncated = (
        ResearchDocumentAnalysisService._split_text(
            "A" * 500
        )
    )

    assert len(chunks) == 2
    assert truncated is True


def test_split_text_rejects_empty_content():
    chunks, truncated = (
        ResearchDocumentAnalysisService._split_text(
            "  \n\t "
        )
    )

    assert chunks == []
    assert truncated is False


def test_evidence_validation_removes_quotes_not_in_document(
    analysis_service,
):
    document, _, db = analysis_service

    service = ResearchDocumentAnalysisService(
        db,
        llm=MagicMock(),
    )

    content = make_content()

    content.key_findings.append(
        DocumentFinding(
            finding="Unsupported claim.",
            evidence=[
                DocumentEvidence(
                    quote="This quote is not in the document."
                )
            ],
        )
    )

    validated = service._validate_content(
        content,
        document.extracted_text,
    )

    assert len(validated.key_findings) == 1

    assert validated.key_findings[0].finding.startswith(
        "The method improves"
    )


def test_analyze_document_generates_and_persists_result(
    analysis_service,
):
    document, repository, db = analysis_service

    segment_result = make_content("Segment summary.")

    final_result = make_content(
        "Consolidated document summary."
    )

    llm = FakeStructuredLLM(
        [
            segment_result,
            final_result,
        ]
    )

    service = ResearchDocumentAnalysisService(
        db,
        llm=llm,
    )

    response = service.analyze_document(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    assert response.document_id == DOCUMENT_ID
    assert response.cached is False

    assert (
        response.result.executive_summary
        == "Consolidated document summary."
    )

    assert len(response.result.key_findings) == 1

    repository.update_analysis.assert_called_once()

    assert (
        document.analysis_source_sha256
        == document.sha256
    )

    assert (
        document.analysis_version
        == service_module.DOCUMENT_ANALYSIS_VERSION
    )

    assert len(llm.calls) == 2


def test_analyze_document_returns_cached_result_without_llm(
    analysis_service,
):
    document, repository, db = analysis_service

    document.analysis = make_content().model_dump(
        mode="json"
    )
    document.analysis_model = "test-model"

    document.analysis_version = (
        service_module.DOCUMENT_ANALYSIS_VERSION
    )

    document.analysis_source_sha256 = document.sha256

    document.analysis_generated_at = datetime.now(
        timezone.utc
    )

    service = ResearchDocumentAnalysisService(db)

    response = service.analyze_document(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    assert response.cached is True
    assert response.model_name == "test-model"

    repository.update_analysis.assert_not_called()


def test_analyze_document_force_refresh_bypasses_cache(
    analysis_service,
):
    document, repository, db = analysis_service

    document.analysis = make_content().model_dump(
        mode="json"
    )
    document.analysis_model = "test-model"

    document.analysis_version = (
        service_module.DOCUMENT_ANALYSIS_VERSION
    )

    document.analysis_source_sha256 = document.sha256

    document.analysis_generated_at = datetime.now(
        timezone.utc
    )

    llm = FakeStructuredLLM(
        [
            make_content(),
            make_content("Fresh summary."),
        ]
    )

    response = ResearchDocumentAnalysisService(
        db,
        llm=llm,
    ).analyze_document(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
        force_refresh=True,
    )

    assert response.cached is False

    assert (
        response.result.executive_summary
        == "Fresh summary."
    )

    repository.update_analysis.assert_called_once()


def test_analyze_document_rejects_document_without_extractable_text(
    analysis_service,
):
    document, repository, db = analysis_service

    document.extracted_text = "  "

    with pytest.raises(
        ResearchDocumentAnalysisValidationError,
        match="No extractable text",
    ):
        ResearchDocumentAnalysisService(db).analyze_document(
            document_id=DOCUMENT_ID,
            project_id=PROJECT_ID,
            user_id=USER_ID,
        )

    repository.update_analysis.assert_not_called()


def test_analyze_document_rejects_document_not_owned(
    analysis_service,
):
    _, repository, db = analysis_service

    repository.get_by_id.return_value = None

    with pytest.raises(
        ResearchDocumentAnalysisNotFoundError
    ):
        ResearchDocumentAnalysisService(db).analyze_document(
            document_id=DOCUMENT_ID,
            project_id=PROJECT_ID,
            user_id=USER_ID,
        )


def test_get_analysis_returns_saved_analysis(analysis_service):
    document, _, db = analysis_service

    document.analysis = make_content().model_dump(
        mode="json"
    )
    document.analysis_model = "test-model"
    document.analysis_version = 1
    document.analysis_source_sha256 = document.sha256

    document.analysis_generated_at = datetime.now(
        timezone.utc
    )

    response = ResearchDocumentAnalysisService(db).get_analysis(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    assert response.cached is True
    assert response.result.document_type == "research paper"


def test_get_analysis_status_returns_not_analyzed_state(
    analysis_service,
):
    document, _, db = analysis_service

    status = ResearchDocumentAnalysisService(
        db
    ).get_analysis_status(
        document_id=DOCUMENT_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    assert status["document_id"] == DOCUMENT_ID
    assert status["analyzed"] is False
    assert status["analysis_version"] is None