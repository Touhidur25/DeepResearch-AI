
import json
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.research_timeline import (
    RESEARCH_TIMELINE_PROMPT,
)
from app.schemas.research_timeline import (
    ResearchTimelineAnalysis,
)


MAX_SOURCE_SUMMARIES = 10
MAX_SUMMARY_LENGTH = 650
MAX_SOURCE_ITEMS = 3
MAX_SOURCE_ITEM_LENGTH = 180
MAX_EVIDENCE_QUOTE_LENGTH = 250

MAX_VERIFIED_FINDINGS = 8
MAX_FINDING_LENGTH = 300

MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def _get_llm():
    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    return ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )


def _normalize_text(value: str) -> str:
    """Normalize whitespace and casing for evidence validation."""

    return re.sub(
        r"\s+",
        " ",
        value,
    ).strip().casefold()


def _compact_text(
    value: str,
    max_length: int,
) -> str:
    """Reduce text length before sending it to the LLM."""

    if not isinstance(value, str):
        return ""

    value = re.sub(
        r"\s+",
        " ",
        value,
    ).strip()

    if len(value) <= max_length:
        return value

    return value[:max_length].rsplit(
        " ",
        1,
    )[0]


def _compact_items(
    items: list[str],
) -> list[str]:
    """Compact source information for the timeline prompt."""

    if not isinstance(items, list):
        return []

    return [
        compacted
        for item in items[:MAX_SOURCE_ITEMS]
        if isinstance(item, str)
        and (
            compacted := _compact_text(
                item,
                MAX_SOURCE_ITEM_LENGTH,
            )
        )
    ]


def _prepare_source_summaries(
    summaries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Prepare compact LLM input while retaining original source
    content separately for evidence validation.
    """

    compact_summaries = []
    summary_map = {}

    for item in summaries[:MAX_SOURCE_SUMMARIES]:
        if not isinstance(item, dict):
            continue

        source_id = item.get("source_id")

        if not isinstance(source_id, str) or not source_id:
            continue

        original_content = item.get(
            "extracted_content",
            "",
        )

        if not isinstance(original_content, str):
            original_content = ""

        if not original_content.strip():
            continue

        summary_map[source_id] = {
            "source_id": source_id,
            "extracted_content": original_content,
        }

        evidence_quotes = item.get(
            "evidence_quotes",
            [],
        )

        if not isinstance(evidence_quotes, list):
            evidence_quotes = []

        compact_summaries.append(
            {
                "source_id": source_id,
                "title": _compact_text(
                    item.get("title", ""),
                    150,
                ),
                "summary": _compact_text(
                    item.get("summary", ""),
                    MAX_SUMMARY_LENGTH,
                ),
                "key_points": _compact_items(
                    item.get("key_points", [])
                ),
                "important_claims": _compact_items(
                    item.get("important_claims", [])
                ),
                "evidence_quotes": [
                    _compact_text(
                        quote,
                        MAX_EVIDENCE_QUOTE_LENGTH,
                    )
                    for quote in evidence_quotes[:3]
                    if isinstance(quote, str) and quote.strip()
                ],
            }
        )

    return compact_summaries, summary_map


def _prepare_verified_findings(
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare a compact list of verified research findings."""

    prepared = []

    for finding in findings[:MAX_VERIFIED_FINDINGS]:
        if not isinstance(finding, dict):
            continue

        prepared.append(
            {
                "finding": _compact_text(
                    finding.get("finding", ""),
                    MAX_FINDING_LENGTH,
                ),
                "confidence": finding.get(
                    "confidence",
                    "unknown",
                ),
                "supporting_source_ids": (
                    finding.get("supporting_source_ids", [])[:5]
                    if isinstance(
                        finding.get("supporting_source_ids", []),
                        list,
                    )
                    else []
                ),
            }
        )

    return prepared


def _extract_response_text(
    response_content: Any,
) -> str:
    """Extract text from a LangChain model response."""

    if isinstance(response_content, str):
        return response_content.strip()

    if isinstance(response_content, list):
        text_parts = []

        for item in response_content:
            if isinstance(item, str):
                text_parts.append(item)

            elif isinstance(item, dict):
                if item.get("type") == "text":
                    text_parts.append(
                        item.get("text", "")
                    )

        return "\n".join(text_parts).strip()

    raise ValueError(
        "The timeline model returned an unsupported response format."
    )


def _parse_json_response(
    response_content: Any,
) -> dict[str, Any]:
    """Parse JSON returned by the model, including fenced JSON."""

    content = _extract_response_text(response_content)

    if not content:
        raise ValueError(
            "The timeline model returned an empty response."
        )

    content = re.sub(
        r"^```(?:json)?\s*",
        "",
        content,
        flags=re.IGNORECASE,
    )

    content = re.sub(
        r"\s*```$",
        "",
        content,
    ).strip()

    try:
        payload = json.loads(content)

    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")

        if start == -1 or end <= start:
            raise ValueError(
                "The timeline model did not return valid JSON."
            )

        payload = json.loads(
            content[start:end + 1]
        )

    if not isinstance(payload, dict):
        raise ValueError(
            "The timeline response must be a JSON object."
        )

    return payload


def _normalize_timeline_payload(
    payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize common model field-name variations into the
    exact Pydantic schema structure.

    Evidence is never assigned to an unknown source.
    """

    events = payload.get("events", [])

    if not isinstance(events, list):
        events = []

    normalized_events = []

    for raw_event in events:
        if not isinstance(raw_event, dict):
            continue

        event = dict(raw_event)

        if "event" not in event and isinstance(
            event.get("title"),
            str,
        ):
            event["event"] = event["title"]

        if "date_label" not in event and isinstance(
            event.get("date"),
            str,
        ):
            event["date_label"] = event["date"]

        event.pop("title", None)
        event.pop("date", None)

        related_source_ids = event.get(
            "related_source_ids",
            [],
        )

        if not isinstance(related_source_ids, list):
            related_source_ids = []

        related_source_ids = [
            source_id
            for source_id in related_source_ids
            if isinstance(source_id, str) and source_id
        ]

        event["related_source_ids"] = related_source_ids

        evidence_items = event.get(
            "evidence",
            [],
        )

        if not isinstance(evidence_items, list):
            evidence_items = []

        normalized_evidence = []

        for evidence in evidence_items:
            if isinstance(evidence, dict):
                source_id = evidence.get("source_id")
                quote = evidence.get("quote")

                if (
                    isinstance(source_id, str)
                    and isinstance(quote, str)
                ):
                    normalized_evidence.append(
                        {
                            "source_id": source_id,
                            "quote": quote,
                        }
                    )

            elif (
                isinstance(evidence, str)
                and len(related_source_ids) == 1
            ):
                normalized_evidence.append(
                    {
                        "source_id": related_source_ids[0],
                        "quote": evidence,
                    }
                )

        event["evidence"] = normalized_evidence

        normalized_events.append(event)

    limitations = payload.get(
        "limitations",
        [],
    )

    if isinstance(limitations, str):
        limitations = [limitations] if limitations.strip() else []

    if not isinstance(limitations, list):
        limitations = []

    limitations = [
        item.strip()
        for item in limitations
        if isinstance(item, str) and item.strip()
    ]

    return {
        "events": normalized_events,
        "limitations": limitations,
    }


def _is_exact_evidence(
    quote: str,
    source_content: str,
) -> bool:
    """Check whether a quotation exists in original source content."""

    normalized_quote = _normalize_text(quote)
    normalized_content = _normalize_text(source_content)

    if len(normalized_quote) < 10:
        return False

    return normalized_quote in normalized_content


def _date_is_grounded(
    date_label: str,
    source_content: str,
) -> bool:
    """
    Validate that the date label is supported by the original
    source content.
    """

    normalized_date = _normalize_text(date_label)
    normalized_content = _normalize_text(source_content)

    if not normalized_date or not normalized_content:
        return False

    if normalized_date in normalized_content:
        return True

    years = re.findall(
        r"\b(?:1[0-9]{3}|20[0-9]{2}|21[0-9]{2})\b",
        normalized_date,
    )

    if not years:
        return False

    if not all(
        year in normalized_content
        for year in years
    ):
        return False

    months = [
        month
        for month in MONTHS
        if re.search(
            rf"\b{month}\b",
            normalized_date,
        )
    ]

    return all(
        re.search(
            rf"\b{month}\b",
            normalized_content,
        )
        for month in months
    )


def _validate_timeline_event(
    event: dict[str, Any],
    summary_map: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """
    Validate event source references, exact quotations, and dates.

    Events with fabricated evidence or unsupported dates are
    rejected.
    """

    declared_ids_list = event.get(
        "related_source_ids",
        [],
    )

    if not isinstance(declared_ids_list, list):
        return None

    declared_ids = set(declared_ids_list)

    if not declared_ids:
        return None

    if len(declared_ids) != len(declared_ids_list):
        return None

    if not all(
        isinstance(source_id, str)
        for source_id in declared_ids
    ):
        return None

    if not declared_ids.issubset(summary_map):
        return None

    date_label = event.get("date_label", "")

    if not isinstance(date_label, str) or not date_label.strip():
        return None

    date_end = event.get("date_end")

    if date_end is not None:
        if not isinstance(date_end, str) or not date_end.strip():
            return None

    raw_evidence = event.get(
        "evidence",
        [],
    )

    if not isinstance(raw_evidence, list):
        return None

    valid_evidence = []
    validated_source_ids = set()
    date_label_supported = False
    date_end_supported = date_end is None

    for evidence in raw_evidence:
        if not isinstance(evidence, dict):
            continue

        source_id = evidence.get("source_id", "")
        quote = evidence.get("quote", "")

        if source_id not in declared_ids:
            continue

        if not isinstance(quote, str) or not quote:
            continue

        source = summary_map.get(source_id)

        if not source:
            continue

        original_content = source.get(
            "extracted_content",
            "",
        )

        if not _is_exact_evidence(
            quote,
            original_content,
        ):
            continue

        valid_evidence.append(
            {
                "source_id": source_id,
                "quote": quote,
            }
        )

        validated_source_ids.add(source_id)

        if _date_is_grounded(
            date_label,
            original_content,
        ):
            date_label_supported = True

        if date_end and _date_is_grounded(
            date_end,
            original_content,
        ):
            date_end_supported = True

    if not valid_evidence:
        return None

    if validated_source_ids != declared_ids:
        return None

    if not date_label_supported:
        return None

    if not date_end_supported:
        return None

    event["related_source_ids"] = sorted(
        validated_source_ids
    )

    event["evidence"] = valid_evidence

    return event


def _timeline_sort_key(
    event: dict[str, Any],
) -> tuple[int, int, int, str]:
    """
    Generate a chronological sort key.

    Supports ISO dates, textual dates, years, decades,
    and century labels.
    """

    date_label = event.get(
        "date_label",
        "",
    ).casefold()

    precision = event.get(
        "date_precision",
        "",
    )

    iso_match = re.search(
        r"\b(1[0-9]{3}|20[0-9]{2}|21[0-9]{2})-(\d{1,2})(?:-(\d{1,2}))?\b",
        date_label,
    )

    if iso_match:
        year = int(iso_match.group(1))
        month_number = int(iso_match.group(2))
        day_number = int(
            iso_match.group(3) or 1
        )

        return (
            0,
            year,
            month_number * 100 + day_number,
            date_label,
        )

    year_match = re.search(
        r"\b(?:1[0-9]{3}|20[0-9]{2}|21[0-9]{2})\b",
        date_label,
    )

    year = None

    if year_match:
        year = int(year_match.group())

    if year is None:
        century_match = re.search(
            r"\b(\d{1,2})(?:st|nd|rd|th)\s+century\b",
            date_label,
        )

        if century_match:
            century = int(century_match.group(1))
            year = (century - 1) * 100 + 1

    if year is None:
        decade_match = re.search(
            r"\b(1[0-9]{3}|20[0-9]{2})s\b",
            date_label,
        )

        if decade_match:
            year = int(decade_match.group(1))

    if year is None:
        return (
            1,
            9999,
            12,
            date_label,
        )

    month_number = 1

    for month, number in MONTHS.items():
        if re.search(
            rf"\b{month}\b",
            date_label,
        ):
            month_number = number
            break

    day_number = 1

    if precision == "exact_date":
        day_match = re.search(
            r"\b(\d{1,2})(?:st|nd|rd|th)?\b",
            date_label,
        )

        if day_match:
            day_number = int(
                day_match.group(1)
            )

    return (
        0,
        year,
        month_number * 100 + day_number,
        date_label,
    )


def _build_empty_result(
    limitation: str,
) -> dict[str, Any]:
    """Build an empty timeline without calling the LLM."""

    return {
        "timeline_events": [],
        "timeline_limitations": [limitation],
        "timeline_count": 0,
        "progress": 97,
        "current_stage": "timeline_generation_completed",
    }


def generate_research_timeline(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Generate a chronological timeline using source evidence.

    Model output is normalized before schema validation.
    All event quotations and dates are validated against
    original extracted source content.
    """

    summaries = state.get("source_summaries") or []

    if not summaries:
        return _build_empty_result(
            "No source summaries are available to generate "
            "a research timeline."
        )

    compact_summaries, summary_map = (
        _prepare_source_summaries(summaries)
    )

    if not compact_summaries:
        return _build_empty_result(
            "No sources with usable extracted content are "
            "available for timeline generation."
        )

    verified_findings = _prepare_verified_findings(
        state.get("verified_findings") or []
    )

    llm = _get_llm()

    output_language = state.get(
        "output_language",
        "english",
    )

    prompt_messages = RESEARCH_TIMELINE_PROMPT.format_messages(
        topic=state.get("topic", ""),
        output_language=output_language,
        source_summaries=compact_summaries,
        verified_findings=verified_findings,
    )

    response = llm.invoke(prompt_messages)

    raw_payload = _parse_json_response(
        response.content
    )

    normalized_payload = _normalize_timeline_payload(
        raw_payload
    )

    result = ResearchTimelineAnalysis.model_validate(
        normalized_payload
    )

    validated_events = []

    for raw_event in result.events:
        event = raw_event.model_dump()

        validated = _validate_timeline_event(
            event,
            summary_map,
        )

        if validated:
            validated_events.append(validated)

    validated_events.sort(
        key=_timeline_sort_key
    )

    limitations = list(result.limitations)

    rejected_count = (
        len(result.events) - len(validated_events)
    )

    if rejected_count:
        limitations.append(
            f"{rejected_count} proposed timeline event(s) "
            "were excluded because their source evidence "
            "or date could not be validated."
        )

    if not validated_events:
        limitations.append(
            "The available sources did not provide enough "
            "verifiable dated evidence to construct a reliable "
            "chronological timeline."
        )

    return {
        "timeline_events": validated_events,
        "timeline_limitations": list(
            dict.fromkeys(limitations)
        ),
        "timeline_count": len(validated_events),
        "progress": 97,
        "current_stage": "timeline_generation_completed",
    }
