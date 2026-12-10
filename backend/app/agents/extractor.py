
import re
from typing import Any

from app.integrations.tavily import (
    TavilyExtractionError,
    extract_tavily,
)


def _clean_extracted_content(content: str) -> str:
    """
    Normalize extracted Markdown without removing
    meaningful article content.
    """

    content = content.replace("\x00", "")

    content = content.replace("\r\n", "\n")
    content = content.replace("\r", "\n")

    content = re.sub(
        r"[ \t]+\n",
        "\n",
        content,
    )

    content = re.sub(
        r"\n{3,}",
        "\n\n",
        content,
    )

    return content.strip()


def _extract_batch(
    urls: list[str],
    extract_depth: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Extract one batch of URLs.
    """

    response = extract_tavily(
        urls=urls,
        extract_depth=extract_depth,
    )

    return (
        response["results"],
        response["failed_results"],
    )


def extract_research_sources(
    state: dict[str, Any],
) -> dict[str, Any]:
    """
    Extract full webpage content for retrieved sources.

    Quick mode uses basic extraction first.
    Failed basic extractions are retried using advanced mode.

    Deep mode uses advanced extraction directly.

    Sources that already contain successfully extracted content
    are preserved without calling Tavily again.
    """

    sources = state.get("sources") or []

    if not sources:
        raise ValueError(
            "No search sources are available for extraction."
        )

    mode = state.get("mode", "quick")

    initial_depth = (
        "advanced" if mode == "deep" else "basic"
    )

    source_by_url = {
        source["url"]: source
        for source in sources
        if source.get("url")
    }

    extracted_by_url: dict[str, dict[str, Any]] = {}
    failed_by_url: dict[str, str] = {}

    urls: list[str] = []

    for url, source in source_by_url.items():
        existing_content = source.get("extracted_content")

        if (
            isinstance(existing_content, str)
            and existing_content.strip()
            and source.get("extraction_status") == "success"
        ):
            extracted_by_url[url] = {
                "content": existing_content,
                "extract_depth": (
                    source.get("extraction_depth")
                    or "pre_extracted"
                ),
            }

        else:
            urls.append(url)

    # Tavily accepts at most 20 URLs per request.
    batches = [
        urls[index:index + 20]
        for index in range(0, len(urls), 20)
    ]

    for batch in batches:
        try:
            results, failures = _extract_batch(
                batch,
                initial_depth,
            )

            for result in results:
                url = result.get("url")
                content = result.get("raw_content") or ""

                if url and content.strip():
                    extracted_by_url[url] = {
                        "content": content,
                        "extract_depth": initial_depth,
                    }

            for failure in failures:
                url = failure.get("url")

                if url:
                    failed_by_url[url] = (
                        failure.get("error")
                        or "Extraction failed."
                    )

        except TavilyExtractionError as exc:
            for url in batch:
                failed_by_url[url] = str(exc)

    # Retry failed URLs using advanced extraction
    # when the initial mode was basic.
    if initial_depth == "basic" and failed_by_url:
        retry_urls = list(failed_by_url.keys())

        for batch_start in range(0, len(retry_urls), 20):
            batch = retry_urls[
                batch_start:batch_start + 20
            ]

            try:
                results, failures = _extract_batch(
                    batch,
                    "advanced",
                )

                for result in results:
                    url = result.get("url")
                    content = result.get("raw_content") or ""

                    if url and content.strip():
                        extracted_by_url[url] = {
                            "content": content,
                            "extract_depth": "advanced",
                        }

                        failed_by_url.pop(url, None)

                for failure in failures:
                    url = failure.get("url")

                    if url:
                        failed_by_url[url] = (
                            failure.get("error")
                            or "Advanced extraction failed."
                        )

            except TavilyExtractionError as exc:
                for url in batch:
                    failed_by_url[url] = str(exc)

    processed_sources = []
    updated_sources = []

    for source in sources:
        url = source.get("url", "")
        extracted = extracted_by_url.get(url)

        if extracted:
            cleaned_content = _clean_extracted_content(
                extracted["content"]
            )

            if cleaned_content:
                processed_source = {
                    **source,
                    "extracted_content": cleaned_content,
                    "content_length": len(cleaned_content),
                    "extraction_status": "success",
                    "extraction_depth": extracted[
                        "extract_depth"
                    ],
                    "extraction_error": None,
                }

            else:
                processed_source = {
                    **source,
                    "extracted_content": "",
                    "content_length": 0,
                    "extraction_status": "failed",
                    "extraction_depth": None,
                    "extraction_error": (
                        "Extracted webpage content was empty."
                    ),
                }

        else:
            processed_source = {
                **source,
                "extracted_content": "",
                "content_length": 0,
                "extraction_status": "failed",
                "extraction_depth": None,
                "extraction_error": failed_by_url.get(
                    url,
                    "No extracted content was returned.",
                ),
            }

        processed_sources.append(processed_source)
        updated_sources.append(processed_source)

    successful_count = sum(
        source["extraction_status"] == "success"
        for source in processed_sources
    )

    failed_count = (
        len(processed_sources) - successful_count
    )

    extraction_errors = [
        {
            "url": source["url"],
            "error": source["extraction_error"],
        }
        for source in processed_sources
        if source["extraction_status"] == "failed"
    ]

    return {
        "sources": updated_sources,
        "processed_sources": processed_sources,
        "extraction_errors": extraction_errors,
        "extracted_source_count": successful_count,
        "failed_extraction_count": failed_count,
    }
