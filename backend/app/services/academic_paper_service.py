
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import urlsplit

from app.integrations.academic_papers import (
    search_arxiv_papers,
    search_crossref_papers,
    search_semantic_scholar_papers,
)


AVAILABLE_PROVIDERS = {
    "arxiv": search_arxiv_papers,
    "crossref": search_crossref_papers,
    "semantic_scholar": search_semantic_scholar_papers,
}


class AcademicPaperSearchValidationError(ValueError):
    pass


def _normalize_doi(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None

    return (
        value.strip()
        .lower()
        .removeprefix("https://doi.org/")
        .removeprefix("http://doi.org/")
        .removeprefix("doi:")
    )


def _normalize_url(value: str) -> str:
    parsed = urlsplit(value.strip())

    hostname = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/") or "/"

    return f"{hostname}{path}"


def _deduplicate_papers(
    papers: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    unique: dict[str, dict[str, Any]] = {}

    for paper in papers:
        doi = _normalize_doi(paper.get("doi"))
        url = paper.get("url")

        if doi:
            key = f"doi:{doi}"
        elif isinstance(url, str) and url.strip():
            key = f"url:{_normalize_url(url)}"
        else:
            title = str(paper.get("title") or "").lower().strip()
            if not title:
                continue
            key = f"title:{title}"

        existing = unique.get(key)

        if existing is None:
            unique[key] = paper
            continue

        existing_providers = set(
            existing.get("providers") or [existing.get("provider")]
        )
        existing_providers.add(paper.get("provider"))

        if (
            len(paper.get("abstract") or "")
            > len(existing.get("abstract") or "")
        ):
            merged = {**existing, **paper}
        else:
            merged = dict(existing)

        merged["providers"] = sorted(
            provider
            for provider in existing_providers
            if provider
        )

        unique[key] = merged

    return sorted(
        unique.values(),
        key=lambda item: float(item.get("score") or 0),
        reverse=True,
    )


def search_academic_papers(
    *,
    query: str,
    from_year: int | None = None,
    to_year: int | None = None,
    providers: list[str] | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    query = query.strip() if isinstance(query, str) else ""

    if len(query) < 3:
        raise AcademicPaperSearchValidationError(
            "Academic search query must contain at least 3 characters."
        )

    if len(query) > 500:
        raise AcademicPaperSearchValidationError(
            "Academic search query cannot exceed 500 characters."
        )

    current_year = 2100

    if from_year is not None and not 1900 <= from_year <= current_year:
        raise AcademicPaperSearchValidationError(
            "from_year must be between 1900 and 2100."
        )

    if to_year is not None and not 1900 <= to_year <= current_year:
        raise AcademicPaperSearchValidationError(
            "to_year must be between 1900 and 2100."
        )

    if (
        from_year is not None
        and to_year is not None
        and from_year > to_year
    ):
        raise AcademicPaperSearchValidationError(
            "from_year cannot be greater than to_year."
        )

    if not 1 <= limit <= 100:
        raise AcademicPaperSearchValidationError(
            "limit must be between 1 and 100."
        )

    if not 0 <= offset <= 10000:
        raise AcademicPaperSearchValidationError(
            "offset must be between 0 and 10000."
        )

    # None means use all available providers.
    # An explicitly empty list must be rejected.
    selected_providers = (
        list(AVAILABLE_PROVIDERS)
        if providers is None
        else providers
    )

    if not selected_providers:
        raise AcademicPaperSearchValidationError(
            "At least one academic provider must be selected."
        )

    invalid_providers = (
        set(selected_providers) - set(AVAILABLE_PROVIDERS)
    )

    if invalid_providers:
        raise AcademicPaperSearchValidationError(
            "Unsupported providers: "
            + ", ".join(sorted(invalid_providers))
        )

    selected_providers = list(dict.fromkeys(selected_providers))

    all_papers: list[dict[str, Any]] = []
    provider_errors: dict[str, str] = {}
    providers_succeeded: list[str] = []

    provider_limit = min(max(limit + offset, 10), 100)

    with ThreadPoolExecutor(
        max_workers=len(selected_providers)
    ) as executor:
        futures = {
            executor.submit(
                AVAILABLE_PROVIDERS[provider],
                query,
                provider_limit,
                from_year,
                to_year,
            ): provider
            for provider in selected_providers
        }

        for future in as_completed(futures):
            provider = futures[future]

            try:
                results = future.result()

                if not isinstance(results, list):
                    raise TypeError(
                        "Provider returned an invalid response."
                    )

                all_papers.extend(results)
                providers_succeeded.append(provider)

            except Exception as exc:
                provider_errors[provider] = (
                    f"{type(exc).__name__}: {exc}"
                )

    deduplicated = _deduplicate_papers(all_papers)

    total = len(deduplicated)
    items = deduplicated[offset:offset + limit]

    return {
        "query": query,
        "items": items,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(items) < total,
        "providers_requested": selected_providers,
        "providers_succeeded": sorted(providers_succeeded),
        "provider_errors": provider_errors,
    }
