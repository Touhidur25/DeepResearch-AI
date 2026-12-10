
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.citation_explorer_service import (
    CitationExplorerService,
)


@pytest.fixture
def task_id():
    return uuid.uuid4()


@pytest.fixture
def research_payload():
    return {
        "sources": [
            {
                "source_id": "source-1",
                "title": "Research Source One",
                "url": "https://example.com/research",
                "author": "Author One",
                "publisher": "Example Research",
                "extracted_content": (
                    "Artificial intelligence can improve "
                    "research productivity and information retrieval."
                ),
            },
            {
                "source_id": "source-2",
                "title": "Research Source Two",
                "url": "https://example.org/report",
                "extracted_content": (
                    "Machine learning supports automated data analysis."
                ),
            },
        ],
        "assessed_sources": [
            {
                "source_id": "source-1",
                "category": "academic_paper",
                "publisher_type": "Research organization",
                "relevance_score": 0.95,
                "authority_score": 0.90,
                "content_quality_score": 0.88,
                "evidence_quality_score": 0.92,
                "assessment_reasons": ["Relevant research evidence"],
                "limitations": ["Limited sample size"],
            }
        ],
        "verified_findings": [
            {
                "finding": (
                    "AI can improve research productivity."
                ),
                "explanation": "Supported by the extracted source.",
                "supporting_source_ids": ["source-1"],
                "verified_source_ids": ["source-1"],
                "unsupported_source_ids": [],
                "confidence": "high",
                "verification_status": "verified",
                "verification_explanation": "Evidence matched.",
                "evidence": [
                    {
                        "source_id": "source-1",
                        "quote": (
                            "Artificial intelligence can improve "
                            "research productivity"
                        ),
                    }
                ],
            },
            {
                "finding": (
                    "Machine learning supports automated analysis."
                ),
                "explanation": "Supported by another source.",
                "supporting_source_ids": ["source-2"],
                "confidence": "medium",
                "evidence": [
                    {
                        "source_id": "source-2",
                        "quote": (
                            "Machine learning supports automated data analysis"
                        ),
                    }
                ],
            },
        ],
    }


@pytest.fixture
def service(task_id, research_payload):
    db = MagicMock()
    instance = CitationExplorerService(db)

    instance.repository.get_result_by_task = MagicMock(
        return_value=SimpleNamespace(
            result=research_payload,
        )
    )

    return instance


def test_list_citations_returns_all_evidence_citations(
    service,
    task_id,
):
    response = service.list_citations(task_id)

    assert response.task_id == str(task_id)
    assert response.total == 2
    assert len(response.citations) == 2


def test_citation_contains_source_metadata(service, task_id):
    response = service.list_citations(task_id)

    citation = next(
        item
        for item in response.citations
        if item.source_id == "source-1"
    )

    assert citation.title == "Research Source One"
    assert citation.url == "https://example.com/research"
    assert citation.author == "Author One"
    assert citation.publisher == "Example Research"
    assert citation.source_category == "academic_paper"
    assert citation.relevance_score == 0.95
    assert citation.authority_score == 0.90
    assert citation.content_quality_score == 0.88
    assert citation.evidence_quality_score == 0.92


def test_exact_quote_is_verified(service, task_id):
    response = service.list_citations(task_id)

    citation = next(
        item
        for item in response.citations
        if item.source_id == "source-1"
    )

    assert citation.validation_status == "verified"


def test_quote_matching_ignores_case_and_whitespace():
    assert CitationExplorerService._quote_exists(
        "Artificial   Intelligence CAN improve research productivity.",
        "artificial intelligence can improve research productivity.",
    )


def test_missing_source_is_detected(
    service,
    task_id,
    research_payload,
):
    research_payload["verified_findings"][0]["evidence"][0][
        "source_id"
    ] = "missing-source"

    response = service.list_citations(task_id)

    citation = next(
        item
        for item in response.citations
        if item.source_id == "missing-source"
    )

    assert citation.validation_status == "source_missing"


def test_quote_not_found_is_detected(
    service,
    task_id,
    research_payload,
):
    research_payload["verified_findings"][0]["evidence"][0][
        "quote"
    ] = "This quote does not exist in the original source."

    response = service.list_citations(task_id)

    citation = next(
        item
        for item in response.citations
        if item.source_id == "source-1"
    )

    assert citation.validation_status == "quote_not_found"


def test_missing_extracted_content_is_not_verified(
    service,
    task_id,
    research_payload,
):
    research_payload["sources"][0].pop("extracted_content")

    response = service.list_citations(task_id)

    citation = next(
        item
        for item in response.citations
        if item.source_id == "source-1"
    )

    assert citation.validation_status == "quote_not_found"


def test_duplicate_source_and_quote_produce_one_citation(
    service,
    task_id,
    research_payload,
):
    research_payload["verified_findings"].append({
        "finding": "A second claim uses the same evidence.",
        "explanation": "Another finding.",
        "supporting_source_ids": ["source-1"],
        "confidence": "medium",
        "evidence": [
            {
                "source_id": "source-1",
                "quote": (
                    "Artificial intelligence can improve "
                    "research productivity"
                ),
            }
        ],
    })

    response = service.list_citations(task_id)

    matching = [
        item
        for item in response.citations
        if item.source_id == "source-1"
    ]

    assert len(matching) == 1
    assert matching[0].claims_count == 2


def test_different_quotes_from_same_source_are_separate_citations(
    service,
    task_id,
    research_payload,
):
    research_payload["verified_findings"].append({
        "finding": "Another claim from the same source.",
        "explanation": "Different supporting evidence.",
        "supporting_source_ids": ["source-1"],
        "confidence": "medium",
        "evidence": [
            {
                "source_id": "source-1",
                "quote": "AI can improve research productivity",
            }
        ],
    })

    response = service.list_citations(task_id)

    matching = [
        item
        for item in response.citations
        if item.source_id == "source-1"
    ]

    assert len(matching) == 2


def test_citation_id_is_deterministic():
    first = CitationExplorerService._make_citation_id(
        "source-1",
        "Some supporting evidence.",
    )
    second = CitationExplorerService._make_citation_id(
        "source-1",
        " SOME   SUPPORTING EVIDENCE. ",
    )

    assert first == second


def test_get_citation_returns_linked_claims(
    service,
    task_id,
):
    listing = service.list_citations(task_id)

    citation = next(
        item
        for item in listing.citations
        if item.source_id == "source-1"
    )

    detail = service.get_citation(
        task_id,
        citation.citation_id,
    )

    assert detail.citation_id == citation.citation_id
    assert detail.extracted_content_available is True
    assert len(detail.claims) == 1
    assert detail.claims[0].finding == (
        "AI can improve research productivity."
    )
    assert detail.claims[0].verification_status == "verified"
    assert detail.claims[0].evidence_status == "verified"
    assert detail.assessment_reasons == [
        "Relevant research evidence"
    ]
    assert detail.source_limitations == ["Limited sample size"]


def test_get_evidence_returns_validated_quote(
    service,
    task_id,
):
    listing = service.list_citations(task_id)
    citation = listing.citations[0]

    response = service.get_evidence(
        task_id,
        citation.citation_id,
    )

    assert response.task_id == str(task_id)
    assert response.is_valid is True
    assert response.validation_status == "verified"
    assert response.extracted_content_available is True


def test_list_claims_returns_evidence_references(
    service,
    task_id,
):
    response = service.list_claims(task_id)

    assert response.task_id == str(task_id)
    assert response.total == 2
    assert all(
        claim.evidence_status == "verified"
        for claim in response.claims
    )


def test_missing_citation_raises_lookup_error(
    service,
    task_id,
):
    with pytest.raises(LookupError):
        service.get_citation(task_id, "unknown-citation")


def test_missing_evidence_citation_raises_lookup_error(
    service,
    task_id,
):
    with pytest.raises(LookupError):
        service.get_evidence(task_id, "unknown-citation")


def test_missing_research_result_raises_lookup_error(
    service,
    task_id,
):
    service.repository.get_result_by_task.return_value = None

    with pytest.raises(LookupError):
        service.list_citations(task_id)


def test_invalid_research_result_format_raises_value_error(
    service,
    task_id,
):
    service.repository.get_result_by_task.return_value = (
        SimpleNamespace(result=[])
    )

    with pytest.raises(ValueError):
        service.list_citations(task_id)


def test_empty_result_returns_empty_citation_list(
    service,
    task_id,
):
    service.repository.get_result_by_task.return_value = (
        SimpleNamespace(result={})
    )

    response = service.list_citations(task_id)

    assert response.total == 0
    assert response.citations == []


def test_findings_without_evidence_are_not_citations(
    service,
    task_id,
    research_payload,
):
    research_payload["verified_findings"].append({
        "finding": "A claim without evidence.",
        "explanation": "No evidence attached.",
        "supporting_source_ids": ["source-1"],
        "confidence": "low",
        "evidence": [],
    })

    response = service.list_citations(task_id)

    assert response.total == 2
