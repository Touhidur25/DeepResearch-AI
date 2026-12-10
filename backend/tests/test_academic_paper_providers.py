
from unittest.mock import Mock

from app.integrations import academic_papers


def fake_response(payload=None, text=""):
    response = Mock()
    response.status_code = 200
    response.text = text
    response.json.return_value = payload or {}
    response.raise_for_status.return_value = None
    return response


def test_crossref_provider_normalizes_paper(monkeypatch):
    response = fake_response(
        {
            "message": {
                "items": [
                    {
                        "DOI": "10.1234/test",
                        "title": ["A Research Paper"],
                        "URL": "https://doi.org/10.1234/test",
                        "author": [
                            {
                                "given": "John",
                                "family": "Smith",
                            }
                        ],
                        "published-print": {
                            "date-parts": [[2024, 5, 10]]
                        },
                        "abstract": "<p>Paper abstract</p>",
                        "publisher": "Example Publisher",
                        "container-title": ["Example Journal"],
                        "is-referenced-by-count": 15,
                        "score": 80,
                        "type": "journal-article",
                    }
                ]
            }
        }
    )

    monkeypatch.setattr(
        academic_papers.httpx,
        "get",
        lambda *args, **kwargs: response,
    )

    results = academic_papers.search_crossref_papers(
        query="research",
        limit=10,
    )

    assert len(results) == 1
    assert results[0]["doi"] == "10.1234/test"
    assert results[0]["authors"] == ["John Smith"]
    assert results[0]["published_date"] == "2024-05-10"
    assert results[0]["abstract"] == "Paper abstract"
    assert results[0]["provider"] == "crossref"
    assert results[0]["extraction_status"] == "success"


def test_semantic_scholar_provider_normalizes_paper(monkeypatch):
    response = fake_response(
        {
            "data": [
                {
                    "title": "Semantic Scholar Paper",
                    "year": 2023,
                    "publicationDate": "2023-06-01",
                    "abstract": "Semantic abstract",
                    "url": "https://example.com/paper",
                    "externalIds": {
                        "DOI": "10.1234/semantic",
                    },
                    "authors": [
                        {"name": "Jane Doe"},
                    ],
                    "citationCount": 42,
                    "venue": "Research Journal",
                    "publicationTypes": ["JournalArticle"],
                }
            ]
        }
    )

    monkeypatch.setattr(
        academic_papers.httpx,
        "get",
        lambda *args, **kwargs: response,
    )

    results = academic_papers.search_semantic_scholar_papers(
        query="research",
        limit=10,
    )

    assert len(results) == 1
    assert results[0]["doi"] == "10.1234/semantic"
    assert results[0]["authors"] == ["Jane Doe"]
    assert results[0]["citation_count"] == 42
    assert results[0]["provider"] == "semantic_scholar"


def test_arxiv_provider_parses_atom_response(monkeypatch):
    xml_response = """
    <?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom"
          xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>https://arxiv.org/abs/2401.12345</id>
        <published>2024-01-10T00:00:00Z</published>
        <title>Arxiv Research Paper</title>
        <summary>Arxiv abstract content</summary>
        <author><name>Alex Researcher</name></author>
        <arxiv:doi>10.1234/arxiv</arxiv:doi>
      </entry>
    </feed>
    """

    response = fake_response(text=xml_response)

    monkeypatch.setattr(
        academic_papers.httpx,
        "get",
        lambda *args, **kwargs: response,
    )

    results = academic_papers.search_arxiv_papers(
        query="research",
        limit=10,
    )

    assert len(results) == 1
    assert results[0]["title"] == "Arxiv Research Paper"
    assert results[0]["abstract"] == "Arxiv abstract content"
    assert results[0]["authors"] == ["Alex Researcher"]
    assert results[0]["doi"] == "10.1234/arxiv"


def test_arxiv_provider_filters_by_year(monkeypatch):
    xml_response = """
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>https://arxiv.org/abs/2001.00001</id>
        <published>2020-01-10T00:00:00Z</published>
        <title>Old Paper</title>
        <summary>Old abstract</summary>
      </entry>
      <entry>
        <id>https://arxiv.org/abs/2401.00001</id>
        <published>2024-01-10T00:00:00Z</published>
        <title>New Paper</title>
        <summary>New abstract</summary>
      </entry>
    </feed>
    """

    response = fake_response(text=xml_response)

    monkeypatch.setattr(
        academic_papers.httpx,
        "get",
        lambda *args, **kwargs: response,
    )

    results = academic_papers.search_arxiv_papers(
        query="research",
        limit=10,
        from_year=2023,
        to_year=2025,
    )

    assert len(results) == 1
    assert results[0]["title"] == "New Paper"
