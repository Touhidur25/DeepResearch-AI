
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

from app.integrations.tavily import (
    TavilySearchError,
    search_tavily,
)
from app.services.academic_paper_service import (
    search_academic_papers,
)
from app.services.custom_url_service import fetch_custom_urls


def _normalize_url(url: str) -> str:
    """Normalize URLs to identify duplicate web pages."""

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
    """Generate a stable identifier from a source URL."""

    normalized_url = _normalize_url(url)

    return hashlib.sha256(
        normalized_url.encode("utf-8")
    ).hexdigest()[:16]


def _search_single_query(
    query: str,
    max_results: int,
    search_depth: str,
) -> tuple[str, list[dict[str, Any]], str | None]:
    """Search one query and return its results or error."""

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
    Search planner-generated queries, custom URLs and,
    when enabled, academic paper providers.

    Custom URLs are prioritized during deduplication.
    Academic abstracts are preserved as pre-extracted content.
    """

    queries = state.get("search_queries") or []
    custom_urls = state.get("custom_urls") or []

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

    custom_sources: list[dict[str, Any]] = []
    custom_url_errors: list[str] = []

    if custom_urls:
        custom_sources, custom_url_errors = fetch_custom_urls(
            custom_urls
        )

    all_results: list[dict[str, Any]] = []
    search_errors: list[str] = list(custom_url_errors)

    if unique_queries:
        per_query_limit = min(
            max_sources,
            max(
                3,
                math.ceil(
                    max_sources / len(unique_queries)
                ),
            ),
        )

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

    academic_paper_count = 0
    academic_search_errors: dict[str, str] = {}

    if state.get("include_academic_papers", False):
        topic = state.get("topic", "").strip()

        if topic:
            try:
                academic_result = search_academic_papers(
                    query=topic,
                    limit=min(max_sources, 30),
                    offset=0,
                )

                academic_sources = academic_result["items"]

                for source in academic_sources:
                    source["query"] = topic

                all_results.extend(academic_sources)
                academic_paper_count = len(academic_sources)

                academic_search_errors = (
                    academic_result["provider_errors"]
                )

                for provider, error in academic_search_errors.items():
                    search_errors.append(
                        f"Academic provider '{provider}' failed: {error}"
                    )

            except Exception as exc:
                search_errors.append(
                    f"Academic paper search failed: {exc}"
                )

    # A valid custom URL or academic result is sufficient
    # to continue research when Tavily is unavailable.
    if not all_results and not custom_sources:
        if search_errors:
            raise TavilySearchError(
                "No usable research sources were found. "
                + " | ".join(search_errors)
            )

        raise TavilySearchError(
            "Neither Tavily, academic providers nor custom URLs "
            "returned usable sources."
        )

    deduplicated: dict[str, dict[str, Any]] = {}

    # Custom URLs take priority.
    for source in custom_sources:
        url = source.get("url")

        if not isinstance(url, str) or not url:
            continue

        normalized_url = _normalize_url(url)

        deduplicated[normalized_url] = {
            **source,
            "source_id": _build_source_id(url),
            "normalized_url": normalized_url,
        }

    for result in all_results:
        url = result.get("url")

        if not isinstance(url, str) or not url:
            continue

        normalized_url = _normalize_url(url)

        if normalized_url not in deduplicated:
            source = {
                **result,
                "source_id": _build_source_id(url),
                "normalized_url": normalized_url,
            }

            deduplicated[normalized_url] = source

        else:
            existing_source = deduplicated[normalized_url]

            if existing_source.get("category") == "custom_url":
                continue

            # Prefer academic abstracts when a web result points
            # to the same paper but does not provide an abstract.
            if (
                result.get("source_type") == "academic"
                and not existing_source.get("abstract")
            ):
                existing_source.update(result)

            try:
                new_score = float(result.get("score") or 0)
                old_score = float(
                    existing_source.get("score") or 0
                )
            except (TypeError, ValueError):
                new_score = 0
                old_score = 0

            if new_score > old_score:
                existing_source.update(
                    {
                        "score": new_score,
                        "query": result.get("query"),
                    }
                )

    sources = sorted(
        deduplicated.values(),
        key=lambda source: float(
            source.get("score") or 0
        ),
        reverse=True,
    )[:max_sources]

    final_academic_count = sum(
        source.get("source_type") == "academic"
        for source in sources
    )

    return {
        "sources": sources,
        "search_errors": search_errors,
        "source_count": len(sources),
        "custom_url_count": len(custom_sources),
        "failed_custom_url_count": len(custom_url_errors),
        "academic_paper_count": final_academic_count,
        "academic_search_errors": academic_search_errors,
    }
