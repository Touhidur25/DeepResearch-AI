
import html
import re
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

import httpx


ARXIV_API_URL = "https://export.arxiv.org/api/query"
SEMANTIC_SCHOLAR_API_URL = (
    "https://api.semanticscholar.org/graph/v1/paper/search"
)
CROSSREF_API_URL = "https://api.crossref.org/works"

REQUEST_TIMEOUT = httpx.Timeout(20.0, connect=8.0)


def _clean_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""

    value = html.unescape(value)
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def _normalize_date(value: Any) -> str | None:
    if not value:
        return None

    if isinstance(value, list):
        if not value:
            return None

        value = value[0]

    if isinstance(value, dict):
        date_parts = (
            value.get("date-parts")
            or value.get("dateParts")
        )

        if date_parts and date_parts[0]:
            parts = date_parts[0]

            if len(parts) >= 3:
                return f"{int(parts[0]):04d}-{int(parts[1]):02d}-{int(parts[2]):02d}"

            if len(parts) >= 2:
                return f"{int(parts[0]):04d}-{int(parts[1]):02d}"

            return f"{int(parts[0]):04d}"

        return None

    if isinstance(value, str):
        return value[:10]

    return None


def _year_is_valid(
    published_date: str | None,
    from_year: int | None,
    to_year: int | None,
) -> bool:
    if from_year is None and to_year is None:
        return True

    if not published_date:
        return False

    try:
        year = int(published_date[:4])
    except (TypeError, ValueError):
        return False

    if from_year is not None and year < from_year:
        return False

    if to_year is not None and year > to_year:
        return False

    return True


def _make_paper(
    *,
    title: str,
    url: str,
    abstract: str = "",
    doi: str | None = None,
    authors: list[str] | None = None,
    published_date: str | None = None,
    venue: str | None = None,
    publisher: str | None = None,
    citation_count: int | None = None,
    publication_type: str | None = None,
    provider: str,
    score: float = 0.7,
    external_ids: dict[str, Any] | None = None,
) -> dict[str, Any]:
    clean_title = _clean_text(title)
    clean_abstract = _clean_text(abstract)

    normalized_doi = (
        doi.strip()
        .lower()
        .removeprefix("https://doi.org/")
        .removeprefix("http://doi.org/")
        if isinstance(doi, str) and doi.strip()
        else None
    )

    return {
        "title": clean_title,
        "url": url.strip(),
        "content": clean_abstract,
        "abstract": clean_abstract,
        "extracted_content": clean_abstract,
        "extraction_status": (
            "success" if clean_abstract else "failed"
        ),
        "extraction_depth": (
            "academic_abstract" if clean_abstract else None
        ),
        "extraction_error": (
            None if clean_abstract else "No abstract was provided."
        ),
        "score": max(0.0, min(float(score), 1.0)),
        "published_date": published_date,
        "query": None,
        "source_type": "academic",
        "category": "academic_paper",
        "source_category": "academic_paper",
        "provider": provider,
        "doi": normalized_doi,
        "authors": authors or [],
        "venue": venue,
        "publisher": publisher,
        "citation_count": citation_count,
        "publication_type": publication_type,
        "external_ids": external_ids or {},
    }


def search_arxiv_papers(
    query: str,
    limit: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
) -> list[dict[str, Any]]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": min(limit * 3, 100),
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    response = httpx.get(
        ARXIV_API_URL,
        params=params,
        timeout=REQUEST_TIMEOUT,
        headers={
            "User-Agent": "DeepResearchAI/1.0",
        },
    )
    response.raise_for_status()

    import xml.etree.ElementTree as ET

    # Remove leading whitespace before the XML declaration.
    root = ET.fromstring(response.text.lstrip())

    namespace = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }

    papers: list[dict[str, Any]] = []

    for entry in root.findall("atom:entry", namespace):
        title = entry.findtext(
            "atom:title",
            default="",
            namespaces=namespace,
        )

        abstract = entry.findtext(
            "atom:summary",
            default="",
            namespaces=namespace,
        )

        paper_url = entry.findtext(
            "atom:id",
            default="",
            namespaces=namespace,
        )

        published = _normalize_date(
            entry.findtext(
                "atom:published",
                default=None,
                namespaces=namespace,
            )
        )

        if not title.strip() or not paper_url.strip():
            continue

        if not _year_is_valid(published, from_year, to_year):
            continue

        authors = [
            author.findtext(
                "atom:name",
                default="",
                namespaces=namespace,
            ).strip()
            for author in entry.findall(
                "atom:author",
                namespace,
            )
        ]

        doi = entry.findtext(
            "arxiv:doi",
            default=None,
            namespaces=namespace,
        )

        papers.append(
            _make_paper(
                title=title,
                url=paper_url,
                abstract=abstract,
                doi=doi,
                authors=authors,
                published_date=published,
                provider="arxiv",
                score=0.82,
                external_ids={
                    "arxiv": paper_url.rsplit("/", 1)[-1],
                },
            )
        )

        if len(papers) >= limit:
            break

    return papers


def search_semantic_scholar_papers(
    query: str,
    limit: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {
        "query": query,
        "limit": min(limit * 3, 100),
        "fields": (
            "title,authors,year,abstract,url,externalIds,"
            "citationCount,publicationDate,venue,"
            "publicationTypes,openAccessPdf"
        ),
    }

    if from_year and to_year:
        params["year"] = f"{from_year}-{to_year}"
    elif from_year:
        params["year"] = f"{from_year}-"
    elif to_year:
        params["year"] = f"-{to_year}"

    response = httpx.get(
        SEMANTIC_SCHOLAR_API_URL,
        params=params,
        timeout=REQUEST_TIMEOUT,
        headers={
            "User-Agent": "DeepResearchAI/1.0",
        },
    )
    response.raise_for_status()

    data = response.json()
    papers: list[dict[str, Any]] = []

    for item in data.get("data", []):
        if not isinstance(item, dict):
            continue

        title = item.get("title") or ""
        external_ids = item.get("externalIds") or {}
        doi = external_ids.get("DOI")

        paper_url = (
            item.get("url")
            or (
                f"https://doi.org/{doi}"
                if doi
                else None
            )
        )

        if not title.strip() or not paper_url:
            continue

        published = _normalize_date(
            item.get("publicationDate")
            or item.get("year")
        )

        if not _year_is_valid(published, from_year, to_year):
            continue

        authors = [
            author.get("name", "").strip()
            for author in item.get("authors", [])
            if isinstance(author, dict)
            and author.get("name")
        ]

        citation_count = item.get("citationCount")

        papers.append(
            _make_paper(
                title=title,
                url=paper_url,
                abstract=item.get("abstract") or "",
                doi=doi,
                authors=authors,
                published_date=published,
                venue=item.get("venue"),
                citation_count=(
                    int(citation_count)
                    if isinstance(citation_count, (int, float))
                    else None
                ),
                publication_type=", ".join(
                    item.get("publicationTypes") or []
                ) or None,
                provider="semantic_scholar",
                score=0.85,
                external_ids=external_ids,
            )
        )

        if len(papers) >= limit:
            break

    return papers


def search_crossref_papers(
    query: str,
    limit: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
) -> list[dict[str, Any]]:
    filters: list[str] = []

    if from_year is not None:
        filters.append(f"from-pub-date:{from_year}-01-01")

    if to_year is not None:
        filters.append(f"until-pub-date:{to_year}-12-31")

    params: dict[str, Any] = {
        "query.bibliographic": query,
        "rows": min(limit * 3, 100),
        "select": (
            "DOI,title,author,URL,published-print,"
            "published-online,created,type,publisher,"
            "container-title,is-referenced-by-count,score,abstract"
        ),
        "sort": "relevance",
        "order": "desc",
    }

    if filters:
        params["filter"] = ",".join(filters)

    response = httpx.get(
        CROSSREF_API_URL,
        params=params,
        timeout=REQUEST_TIMEOUT,
        headers={
            "User-Agent": "DeepResearchAI/1.0",
            "Accept": "application/json",
        },
    )
    response.raise_for_status()

    message = response.json().get("message", {})
    papers: list[dict[str, Any]] = []

    for item in message.get("items", []):
        if not isinstance(item, dict):
            continue

        titles = item.get("title") or []
        title = titles[0] if titles else ""

        doi = item.get("DOI")
        paper_url = (
            item.get("URL")
            or (f"https://doi.org/{doi}" if doi else None)
        )

        if not title or not paper_url:
            continue

        published = _normalize_date(
            item.get("published-print")
            or item.get("published-online")
            or item.get("created")
        )

        if not _year_is_valid(published, from_year, to_year):
            continue

        authors = [
            " ".join(
                part
                for part in (
                    author.get("given"),
                    author.get("family"),
                )
                if part
            ).strip()
            for author in item.get("author", [])
            if isinstance(author, dict)
        ]

        raw_score = item.get("score") or 0

        try:
            normalized_score = min(
                max(float(raw_score) / 100.0, 0.0),
                1.0,
            )
        except (TypeError, ValueError):
            normalized_score = 0.7

        citations = item.get("is-referenced-by-count")

        papers.append(
            _make_paper(
                title=title,
                url=paper_url,
                abstract=item.get("abstract") or "",
                doi=doi,
                authors=authors,
                published_date=published,
                venue=(
                    (item.get("container-title") or [None])[0]
                ),
                publisher=item.get("publisher"),
                citation_count=(
                    int(citations)
                    if isinstance(citations, (int, float))
                    else None
                ),
                publication_type=item.get("type"),
                provider="crossref",
                score=normalized_score,
                external_ids={
                    "doi": doi,
                } if doi else {},
            )
        )

        if len(papers) >= limit:
            break

    return papers
