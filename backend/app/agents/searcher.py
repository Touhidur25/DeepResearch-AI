
import hashlib
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import (
    parse_qsl,
    urlencode,
    urlsplit,
    urlunsplit,
)

from app.core.config import settings
from app.integrations.tavily import (
    TavilySearchError,
    search_tavily,
)


def _normalize_url(url: str) -> str:
    """
    Normalize URLs to identify duplicate web pages.
    """

    parsed = urlsplit(url.strip())

    scheme = parsed.scheme.lower() or "https"
    hostname = (parsed.hostname or "").lower()

    if not hostname:
        return url.strip().rstrip("/")

    port = parsed.port

    if port and not (
        (scheme == "https" and port == 443)
        or (scheme == "http" and port == 80)
    ):
        netloc = f"{hostname}:{port}"
    else:
        netloc = hostname

    path = parsed.path.rstrip("/") or "/"

    ignored_parameters = {
        "fbclid",
        "gclid",
        "ref",
        "source",
    }

    query_parameters = [
        (key, value)
        for key, value in parse_qsl(
            parsed.query,
            keep_blank_values=True,
        )
        if not key.lower().startswith("utm_")
        and key.lower() not in ignored_parameters
    ]

    normalized_query = urlencode(
        sorted(query_parameters)
    )

    return urlunsplit(
        (
            scheme,
            netloc,
            path,
            normalized_query,
            "",
        )
    )


def _build_source_id(url: str) -> str:
    """
    Generate a stable identifier from a source URL.
    """

    normalized_url = _normalize_url(url)

    return hashlib.sha256(
        normalized_url.encode("utf-8")
    ).hexdigest()[:16]


def _search_single_query(
    query: str,
    max_results: int,
    search_depth: str,
) -> tuple[str, list[dict[str, Any]], str | None]:
    """
    Search one query and return its results or error.
    """

    try:
        results = search_tavily(
            query=query,
            max_results=max_results,
            search_depth=search_depth,
        )

        return query, results, None

    except Exception as exc:
        return query, [], str(exc)


def search_research_sources(
    state: dict[str, Any],
) -> dict[str, Any]:
    """
    Search all planner-generated queries in parallel.

    Results are deduplicated and limited by max_sources.
    """

    queries = state.get("search_queries") or []

    if not queries:
        topic = state.get("topic", "").strip()

        if not topic:
            raise ValueError(
                "Research topic and search queries are missing."
            )

        queries = [topic]

    max_sources = int(
        state.get("max_sources", 10)
    )

    if not 1 <= max_sources <= 100:
        raise ValueError(
            "max_sources must be between 1 and 100."
        )

    mode = state.get("mode", "quick")

    search_depth = (
        "advanced" if mode == "deep" else "basic"
    )

    unique_queries = list(
        dict.fromkeys(
            query.strip()
            for query in queries
            if isinstance(query, str) and query.strip()
        )
    )

    if not unique_queries:
        raise ValueError(
            "No valid search queries are available."
        )

    per_query_limit = min(
        max_sources,
        max(
            3,
            math.ceil(
                max_sources / len(unique_queries)
            ),
        ),
    )

    all_results: list[dict[str, Any]] = []
    search_errors: list[str] = []

    max_workers = min(
        len(unique_queries),
        5,
    )

    with ThreadPoolExecutor(
        max_workers=max_workers
    ) as executor:
        futures = {
            executor.submit(
                _search_single_query,
                query,
                per_query_limit,
                search_depth,
            ): query
            for query in unique_queries
        }

        for future in as_completed(futures):
            query, results, error = future.result()

            if error:
                search_errors.append(
                    f"Query '{query}' failed: {error}"
                )
                continue

            all_results.extend(results)

    if not all_results:
        if search_errors:
            raise TavilySearchError(
                "All Tavily search queries failed. "
                + " | ".join(search_errors)
            )

        raise TavilySearchError(
            "Tavily did not return any usable sources."
        )

    deduplicated: dict[str, dict[str, Any]] = {}

    for result in all_results:
        normalized_url = _normalize_url(
            result["url"]
        )

        if normalized_url not in deduplicated:
            source = {
                **result,
                "source_id": _build_source_id(
                    result["url"]
                ),
                "normalized_url": normalized_url,
            }

            deduplicated[normalized_url] = source

        elif result["score"] > deduplicated[
            normalized_url
        ]["score"]:
            deduplicated[normalized_url].update(
                {
                    "score": result["score"],
                    "query": result["query"],
                }
            )

    sources = sorted(
        deduplicated.values(),
        key=lambda source: source["score"],
        reverse=True,
    )[:max_sources]

    return {
        "sources": sources,
        "search_errors": search_errors,
        "source_count": len(sources),
    }
