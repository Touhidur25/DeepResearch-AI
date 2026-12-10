
import pytest

from app.services import academic_paper_service as service


def paper(
    provider: str,
    title: str,
    url: str,
    doi: str | None = None,
    abstract: str = "Research abstract",
):
    return {
        "provider": provider,
        "title": title,
        "url": url,
        "doi": doi,
        "abstract": abstract,
        "score": 0.8,
    }


def test_search_combines_all_providers(monkeypatch):
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "arxiv",
        lambda *args: [paper("arxiv", "Paper A", "https://arxiv.org/abs/1")],
    )
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "crossref",
        lambda *args: [paper("crossref", "Paper B", "https://doi.org/10.1/b", "10.1/b")],
    )
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "semantic_scholar",
        lambda *args: [paper("semantic_scholar", "Paper C", "https://example.com/c")],
    )

    result = service.search_academic_papers(
        query="artificial intelligence",
    )

    assert result["total"] == 3
    assert len(result["items"]) == 3
    assert len(result["providers_succeeded"]) == 3
    assert result["provider_errors"] == {}


def test_search_deduplicates_by_doi(monkeypatch):
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "arxiv",
        lambda *args: [
            paper(
                "arxiv",
                "Same Paper",
                "https://arxiv.org/abs/123",
                "10.1234/example",
                "Short abstract",
            )
        ],
    )
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "crossref",
        lambda *args: [
            paper(
                "crossref",
                "Same Paper",
                "https://doi.org/10.1234/example",
                "10.1234/example",
                "A longer and more complete abstract.",
            )
        ],
    )
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "semantic_scholar",
        lambda *args: [],
    )

    result = service.search_academic_papers(
        query="research topic",
    )

    assert result["total"] == 1
    assert result["items"][0]["abstract"] == (
        "A longer and more complete abstract."
    )
    assert set(result["items"][0]["providers"]) == {
        "arxiv",
        "crossref",
    }


def test_search_deduplicates_normalized_urls(monkeypatch):
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "arxiv",
        lambda *args: [
            paper(
                "arxiv",
                "Same Paper",
                "https://example.com/paper/",
            )
        ],
    )
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "crossref",
        lambda *args: [
            paper(
                "crossref",
                "Same Paper",
                "https://example.com/paper",
            )
        ],
    )
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "semantic_scholar",
        lambda *args: [],
    )

    result = service.search_academic_papers(
        query="research topic",
    )

    assert result["total"] == 1


def test_search_continues_when_one_provider_fails(monkeypatch):
    def failed_provider(*args):
        raise RuntimeError("Provider unavailable")

    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "arxiv",
        failed_provider,
    )
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "crossref",
        lambda *args: [
            paper("crossref", "Paper A", "https://example.com/a")
        ],
    )

    result = service.search_academic_papers(
        query="research topic",
        providers=["arxiv", "crossref"],
    )

    assert result["total"] == 1
    assert result["providers_succeeded"] == ["crossref"]
    assert "arxiv" in result["provider_errors"]


def test_search_returns_empty_when_all_providers_fail(monkeypatch):
    def failed_provider(*args):
        raise RuntimeError("Unavailable")

    for provider in service.AVAILABLE_PROVIDERS:
        monkeypatch.setitem(
            service.AVAILABLE_PROVIDERS,
            provider,
            failed_provider,
        )

    result = service.search_academic_papers(
        query="research topic",
    )

    assert result["items"] == []
    assert result["total"] == 0
    assert len(result["provider_errors"]) == 3


def test_search_pagination(monkeypatch):
    monkeypatch.setitem(
        service.AVAILABLE_PROVIDERS,
        "arxiv",
        lambda *args: [
            paper(
                "arxiv",
                f"Paper {index}",
                f"https://example.com/{index}",
            )
            for index in range(5)
        ],
    )

    result = service.search_academic_papers(
        query="research topic",
        providers=["arxiv"],
        limit=2,
        offset=2,
    )

    assert result["total"] == 5
    assert len(result["items"]) == 2
    assert result["offset"] == 2
    assert result["has_more"] is True


@pytest.mark.parametrize(
    "kwargs",
    [
        {"query": "ab"},
        {"query": "research", "from_year": 2025, "to_year": 2020},
        {"query": "research", "limit": 0},
        {"query": "research", "limit": 101},
        {"query": "research", "offset": -1},
        {"query": "research", "providers": ["unknown"]},
        {"query": "research", "providers": []},
    ],
)
def test_search_rejects_invalid_parameters(kwargs):
    with pytest.raises(
        service.AcademicPaperSearchValidationError
    ):
        service.search_academic_papers(**kwargs)
