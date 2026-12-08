
from app.agents.timeline_generator import (
    _build_empty_result,
    _date_is_grounded,
    _timeline_sort_key,
    _validate_timeline_event,
)


def _make_source(
    source_id="source-1",
    content=(
        "On October 1, 2020, the project was officially "
        "launched. This milestone introduced a new platform."
    ),
):
    return {
        "source_id": source_id,
        "extracted_content": content,
    }


def _make_event(
    source_id="source-1",
    date_label="October 1, 2020",
    quote=(
        "On October 1, 2020, the project was officially "
        "launched."
    ),
):
    return {
        "event": "Project launch",
        "description": "The project was officially launched.",
        "date_label": date_label,
        "date_end": None,
        "date_precision": "exact_date",
        "event_type": "milestone",
        "related_source_ids": [source_id],
        "evidence": [
            {
                "source_id": source_id,
                "quote": quote,
            }
        ],
    }


def test_exact_date_is_grounded():
    content = (
        "The platform was launched on October 1, 2020."
    )

    assert _date_is_grounded(
        "October 1, 2020",
        content,
    )


def test_year_is_grounded():
    content = (
        "The technology was first introduced in 2018."
    )

    assert _date_is_grounded(
        "2018",
        content,
    )


def test_month_and_year_are_grounded():
    content = (
        "The announcement was made in March 2021."
    )

    assert _date_is_grounded(
        "March 2021",
        content,
    )


def test_unsupported_date_is_rejected():
    content = (
        "The technology was introduced several years ago."
    )

    assert not _date_is_grounded(
        "2018",
        content,
    )


def test_event_with_valid_evidence_and_date_is_accepted():
    summary_map = {
        "source-1": _make_source(),
    }

    event = _make_event()

    validated = _validate_timeline_event(
        event,
        summary_map,
    )

    assert validated is not None
    assert validated["event"] == "Project launch"
    assert validated["related_source_ids"] == ["source-1"]
    assert len(validated["evidence"]) == 1


def test_event_with_fabricated_quote_is_rejected():
    summary_map = {
        "source-1": _make_source(),
    }

    event = _make_event(
        quote="This quotation does not exist in the source.",
    )

    validated = _validate_timeline_event(
        event,
        summary_map,
    )

    assert validated is None


def test_event_with_unsupported_date_is_rejected():
    summary_map = {
        "source-1": _make_source(),
    }

    event = _make_event(
        date_label="2015",
    )

    validated = _validate_timeline_event(
        event,
        summary_map,
    )

    assert validated is None


def test_event_with_unknown_source_id_is_rejected():
    summary_map = {
        "source-1": _make_source(),
    }

    event = _make_event(
        source_id="unknown-source",
    )

    validated = _validate_timeline_event(
        event,
        summary_map,
    )

    assert validated is None


def test_event_with_missing_evidence_is_rejected():
    summary_map = {
        "source-1": _make_source(),
    }

    event = _make_event()
    event["evidence"] = []

    validated = _validate_timeline_event(
        event,
        summary_map,
    )

    assert validated is None


def test_event_with_multiple_sources_requires_evidence_from_each():
    summary_map = {
        "source-1": _make_source(
            source_id="source-1",
        ),
        "source-2": _make_source(
            source_id="source-2",
            content=(
                "The platform was discussed in a separate article."
            ),
        ),
    }

    event = _make_event()
    event["related_source_ids"] = [
        "source-1",
        "source-2",
    ]

    validated = _validate_timeline_event(
        event,
        summary_map,
    )

    assert validated is None


def test_timeline_events_are_sorted_chronologically():
    events = [
        {
            "date_label": "2022",
            "date_precision": "year",
        },
        {
            "date_label": "2018",
            "date_precision": "year",
        },
        {
            "date_label": "2020",
            "date_precision": "year",
        },
    ]

    sorted_events = sorted(
        events,
        key=_timeline_sort_key,
    )

    assert [
        event["date_label"]
        for event in sorted_events
    ] == [
        "2018",
        "2020",
        "2022",
    ]


def test_months_are_sorted_within_the_same_year():
    events = [
        {
            "date_label": "December 2020",
            "date_precision": "month",
        },
        {
            "date_label": "January 2020",
            "date_precision": "month",
        },
        {
            "date_label": "June 2020",
            "date_precision": "month",
        },
    ]

    sorted_events = sorted(
        events,
        key=_timeline_sort_key,
    )

    assert [
        event["date_label"]
        for event in sorted_events
    ] == [
        "January 2020",
        "June 2020",
        "December 2020",
    ]


def test_empty_timeline_result():
    result = _build_empty_result(
        "No usable sources are available."
    )

    assert result["timeline_events"] == []
    assert result["timeline_count"] == 0
    assert result["timeline_limitations"] == [
        "No usable sources are available."
    ]
    assert result["progress"] == 97
    assert (
        result["current_stage"]
        == "timeline_generation_completed"
    )
