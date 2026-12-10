
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.source_explorer_service import (
    SourceExplorerService,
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
                "title": "Artificial Intelligence Research",
                "url": "https://example.com/ai",
                "author": "Author One",
                "publisher": "Example Research",
                "published_at": "2026-01-10",
                "retrieved_at": "2026-01-12",
                "extracted_content": (
                    "Artificial intelligence improves research "
                    "productivity and information retrieval."
                ),
            },
            {
                "source_id": "source-2",
                "title": "Machine Learning Report",
                "url": "https://example.org/ml",
                "author": "Author Two",
                "publisher": "Example Organization",
                "extracted_content": (
                    "Machine learning supports automated data analysis."
                ),
            },
            {
                "source_id": "source-3",
                "title": "Uncited Research Source",
                "url": "https://example.net/uncited",
                "publisher": "Independent Publisher",
                "extracted_content": (
                    "This source has not been cited by any finding."
                ),
            },
        ],
        "source_summaries": [
            {
                "source_id": "source-1",
                "title": "AI Research Summary",
                "summary": "A summary of AI research.",
                "extracted_content": (
                    "Artificial intelligence improves research "
                    "productivity and information retrieval."
                ),
            },
        ],
        "assessed_sources": [
            {
                "source_id": "source-1",
                "category": "academic_paper",
                "publisher_type": "Research organization",
                "credibility_score": 0.95,
                "relevance_score": 0.92,
                "authority_score": 0.90,
                "content_quality_score": 0.88,
                "evidence_quality_score": 0.93,
                "assessment_reasons": [
                    "Relevant research evidence",
                    "Reliable publisher",
                ],
                "limitations": [
                    "Limited sample size",
                ],
            },
            {
                "source_id": "source-2",
                "category": "technical_report",
                "publisher_type": "Research organization",
                "credibility_score": 0.75,
                "relevance_score": 0.80,
                "authority_score": 0.70,
                "content_quality_score": 0.78,
                "evidence_quality_score": 0.76,
                "assessment_reasons": [
                    "Relevant technical report",
                ],
                "limitations": [],
            },
        ],
        "verified_findings": [
            {
                "finding": (
                    "AI can improve research productivity."
                ),
                "explanation": (
                    "The source provides supporting evidence."
                ),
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
                            "Artificial intelligence improves "
                            "research productivity"
                        ),
                    }
                ],
            },
            {
                "finding": (
                    "Machine learning supports automated analysis."
                ),
                "explanation": (
                    "The report supports this finding."
                ),
                "supporting_source_ids": ["source-2"],
                "verified_source_ids": ["source-2"],
                "unsupported_source_ids": [],
                "confidence": "medium",
                "verification_status": "verified",
                "verification_explanation": "Evidence matched.",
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
    instance = SourceExplorerService(db)

    instance.citation_service._get_result_payload = MagicMock(
        return_value=research_payload,
    )

    return instance


def test_list_sources_returns_all_collected_sources(
    service,
    task_id,
):
    response = service.list_sources(task_id)

    assert response.task_id == str(task_id)
    assert response.total == 3
    assert len(response.sources) == 3


def test_uncited_source_is_included(
    service,
    task_id,
):
    response = service.list_sources(task_id)

    source = next(
        item
        for item in response.sources
        if item.source_id == "source-3"
    )

    assert source.title == "Uncited Research Source"
    assert source.findings_count == 0
    assert source.evidence_count == 0
    assert source.extracted_content_available is True


def test_source_metadata_is_merged(
    service,
    task_id,
):
    response = service.list_sources(task_id)

    source = next(
        item
        for item in response.sources
        if item.source_id == "source-1"
    )

    assert source.title == "AI Research Summary"
    assert source.url == "https://example.com/ai"
    assert source.author == "Author One"
    assert source.publisher == "Example Research"
    assert source.source_category == "academic_paper"
    assert source.publisher_type == "Research organization"
    assert source.credibility_score == 0.95
    assert source.relevance_score == 0.92
    assert source.authority_score == 0.90
    assert source.content_quality_score == 0.88
    assert source.evidence_quality_score == 0.93
    assert source.summary == "A summary of AI research."


def test_source_metrics_are_calculated(
    service,
    task_id,
):
    response = service.list_sources(task_id)

    source = next(
        item
        for item in response.sources
        if item.source_id == "source-1"
    )

    assert source.findings_count == 1
    assert source.evidence_count == 1
    assert source.citation_count == 1


def test_query_filter_matches_source_title(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        query="Artificial Intelligence",
    )

    assert response.total == 1
    assert response.sources[0].source_id == "source-1"


def test_query_filter_matches_publisher(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        query="Independent Publisher",
    )

    assert response.total == 1
    assert response.sources[0].source_id == "source-3"


def test_category_filter(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        category="academic_paper",
    )

    assert response.total == 1
    assert response.sources[0].source_id == "source-1"


def test_publisher_type_filter(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        publisher_type="Research organization",
    )

    assert response.total == 2
    assert {
        item.source_id for item in response.sources
    } == {"source-1", "source-2"}


def test_minimum_credibility_filter(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        min_credibility=0.90,
    )

    assert response.total == 1
    assert response.sources[0].source_id == "source-1"


def test_minimum_relevance_filter(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        min_relevance=0.90,
    )

    assert response.total == 1
    assert response.sources[0].source_id == "source-1"


def test_combined_filters(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        category="academic_paper",
        publisher_type="Research organization",
        min_credibility=0.90,
        min_relevance=0.90,
    )

    assert response.total == 1
    assert response.sources[0].source_id == "source-1"


def test_no_matching_filter_returns_empty_list(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        query="nonexistent-source",
    )

    assert response.total == 0
    assert response.sources == []
    assert response.has_more is False


def test_pagination_returns_requested_page(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        offset=1,
        limit=1,
    )

    assert response.total == 3
    assert response.offset == 1
    assert response.limit == 1
    assert len(response.sources) == 1
    assert response.has_more is True


def test_last_page_has_no_more_results(
    service,
    task_id,
):
    response = service.list_sources(
        task_id,
        offset=2,
        limit=1,
    )

    assert response.total == 3
    assert len(response.sources) == 1
    assert response.has_more is False


def test_get_source_returns_details(
    service,
    task_id,
):
    detail = service.get_source(
        task_id,
        "source-1",
    )

    assert detail.source_id == "source-1"
    assert detail.title == "AI Research Summary"
    assert detail.credibility_score == 0.95
    assert detail.assessment_reasons == [
        "Relevant research evidence",
        "Reliable publisher",
    ]
    assert detail.source_limitations == [
        "Limited sample size",
    ]
    assert detail.findings_count == 1


def test_get_source_finds_uncited_source(
    service,
    task_id,
):
    detail = service.get_source(
        task_id,
        "source-3",
    )

    assert detail.source_id == "source-3"
    assert detail.findings_count == 0
    assert detail.evidence_count == 0


def test_missing_source_raises_lookup_error(
    service,
    task_id,
):
    with pytest.raises(LookupError):
        service.get_source(
            task_id,
            "unknown-source",
        )


def test_source_findings_returns_linked_findings(
    service,
    task_id,
):
    response = service.get_source_findings(
        task_id,
        "source-1",
    )

    assert response.task_id == str(task_id)
    assert response.source_id == "source-1"
    assert response.total == 1
    assert response.findings[0].finding == (
        "AI can improve research productivity."
    )
    assert response.findings[0].quote == (
        "Artificial intelligence improves research productivity"
    )
    assert response.findings[0].evidence_status == "verified"


def test_source_findings_excludes_unrelated_findings(
    service,
    task_id,
):
    response = service.get_source_findings(
        task_id,
        "source-1",
    )

    assert all(
        "source-2" not in item.supporting_source_ids
        for item in response.findings
    )


def test_source_findings_detects_invalid_quote(
    service,
    task_id,
    research_payload,
):
    research_payload["verified_findings"][0]["evidence"][0][
        "quote"
    ] = "This quote does not exist in the source."

    response = service.get_source_findings(
        task_id,
        "source-1",
    )

    assert response.total == 1
    assert response.findings[0].evidence_status == "quote_not_found"


def test_source_findings_detects_missing_source(
    service,
    task_id,
    research_payload,
):
    research_payload["verified_findings"][0]["evidence"][0][
        "source_id"
    ] = "missing-source"

    response = service.get_source_findings(
        task_id,
        "missing-source",
    )

    assert response.total == 1
    assert response.findings[0].evidence_status == "source_missing"


def test_source_content_returns_summary_and_extracted_content(
    service,
    task_id,
):
    response = service.get_source_content(
        task_id,
        "source-1",
    )

    assert response.task_id == str(task_id)
    assert response.source_id == "source-1"
    assert response.title == "AI Research Summary"
    assert response.url == "https://example.com/ai"
    assert response.summary == "A summary of AI research."
    assert response.content_available is True
    assert "Artificial intelligence improves research" in (
        response.extracted_content
    )


def test_source_content_without_extracted_content(
    service,
    task_id,
    research_payload,
):
    research_payload["sources"][2].pop("extracted_content")

    response = service.get_source_content(
        task_id,
        "source-3",
    )

    assert response.content_available is False
    assert response.extracted_content is None


def test_missing_source_content_raises_lookup_error(
    service,
    task_id,
):
    with pytest.raises(LookupError):
        service.get_source_content(
            task_id,
            "unknown-source",
        )


def test_missing_research_result_raises_lookup_error(
    service,
    task_id,
):
    service.citation_service._get_result_payload.return_value = None

    with pytest.raises(LookupError):
        service.list_sources(task_id)


def test_invalid_research_result_raises_value_error(
    service,
    task_id,
):
    service.citation_service._get_result_payload.side_effect = (
        ValueError("Invalid research result payload.")
    )

    with pytest.raises(ValueError):
        service.list_sources(task_id)


def test_empty_result_returns_empty_source_list(
    service,
    task_id,
):
    service.citation_service._get_result_payload.return_value = {}

    response = service.list_sources(task_id)

    assert response.total == 0
    assert response.sources == []
