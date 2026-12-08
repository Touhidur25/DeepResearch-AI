
from typing import Any

from tavily import TavilyClient

from app.core.config import settings


class TavilySearchError(RuntimeError):
    """Raised when Tavily search cannot be completed."""


class TavilyExtractionError(RuntimeError):
    """Raised when Tavily content extraction cannot be completed."""


def _get_tavily_client() -> TavilyClient:
    api_key = settings.TAVILY_API_KEY.strip()

    if not api_key:
        raise RuntimeError(
            "TAVILY_API_KEY is not configured."
        )

    return TavilyClient(api_key=api_key)


def search_tavily(
    query: str,
    max_results: int = 5,
    search_depth: str = "basic",
) -> list[dict[str, Any]]:
    """
    Execute a Tavily web search and return normalized results.
    """

    if search_depth not in {"basic", "advanced"}:
        raise ValueError(
            "search_depth must be 'basic' or 'advanced'."
        )

    try:
        client = _get_tavily_client()

        response = client.search(
            query=query,
            search_depth=search_depth,
            topic="general",
            max_results=max_results,
            include_answer=False,
            include_raw_content=False,
        )

    except Exception as exc:
        raise TavilySearchError(
            f"Tavily search failed for query: {query}"
        ) from exc

    normalized_results = []

    for item in response.get("results", []):
        url = item.get("url")
        title = item.get("title")
        content = item.get("content")

        if not url or not content:
            continue

        normalized_results.append(
            {
                "title": title or "Untitled source",
                "url": url,
                "content": content,
                "score": float(item.get("score") or 0.0),
                "published_date": item.get("published_date"),
                "query": query,
                "source_type": "web",
            }
        )

    return normalized_results


def extract_tavily(
    urls: list[str],
    extract_depth: str = "basic",
) -> dict[str, Any]:
    """
    Extract webpage content from a list of URLs.

    Tavily supports up to 20 URLs per extraction request.
    """

    if not urls:
        return {
            "results": [],
            "failed_results": [],
        }

    if len(urls) > 20:
        raise ValueError(
            "A Tavily extraction request supports at most 20 URLs."
        )

    if extract_depth not in {"basic", "advanced"}:
        raise ValueError(
            "extract_depth must be 'basic' or 'advanced'."
        )

    try:
        client = _get_tavily_client()

        response = client.extract(
            urls=urls,
            extract_depth=extract_depth,
            format="markdown",
            include_images=False,
            timeout=60.0,
        )

        return {
            "results": response.get("results", []),
            "failed_results": response.get(
                "failed_results",
                [],
            ),
        }

    except Exception as exc:
        raise TavilyExtractionError(
            "Tavily webpage extraction request failed."
        ) from exc
