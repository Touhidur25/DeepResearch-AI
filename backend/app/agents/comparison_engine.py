
import json
import re
from typing import Any

from langchain_groq import ChatGroq

from app.core.config import settings
from app.prompts.comparison import COMPARISON_ANALYSIS_PROMPT
from app.schemas.comparison import (
    ComparisonAnalysis,
    ComparisonCriterion,
    ComparisonEvaluation,
    ComparisonScenario,
    ComparisonSubject,
)


MAX_SOURCE_SUMMARIES = 10
MAX_FINDINGS = 10
MAX_CONTRADICTIONS = 5

MAX_SUMMARY_LENGTH = 700
MAX_SOURCE_ITEM_LENGTH = 250
MAX_EVIDENCE_QUOTE_LENGTH = 300
MAX_FINDING_LENGTH = 500
MAX_FINDING_EXPLANATION_LENGTH = 300
MAX_VERIFICATION_EXPLANATION_LENGTH = 200
MAX_CONTRADICTION_TOPIC_LENGTH = 160
MAX_CONTRADICTION_EXPLANATION_LENGTH = 250
MAX_CONTRADICTION_REASON_LENGTH = 180
MAX_COMMON_THEMES = 8
MAX_COMMON_THEME_LENGTH = 180


def _get_llm() -> ChatGroq:
    """Initialize the configured Groq chat model."""

    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")

    return ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )


def _normalize_text(value: str) -> str:
    """Normalize whitespace and case for evidence comparison."""

    return re.sub(r"\s+", " ", value).strip().casefold()


def _compact_list(
    values: list[Any],
    max_items: int,
    max_text_length: int,
) -> list[Any]:
    """Limit list size and compact its string or dictionary items."""

    compacted = []

    for value in values[:max_items]:
        if isinstance(value, str):
            compacted.append(value[:max_text_length])

        elif isinstance(value, dict):
            compact_item = {}

            for key, item in value.items():
                if isinstance(item, str):
                    compact_item[key] = item[:max_text_length]

                elif isinstance(item, list):
                    compact_item[key] = item[:5]

                elif isinstance(item, (int, float, bool)) or item is None:
                    compact_item[key] = item

            compacted.append(compact_item)

    return compacted


def _extract_evidence_quotes(
    extracted_content: str,
    existing_quotes: list[Any],
) -> list[str]:
    """Prepare exact source quotations for the LLM prompt."""

    quotes = []
    seen = set()

    candidates = []

    for quote in existing_quotes:
        if isinstance(quote, str):
            candidates.append(quote)

        elif isinstance(quote, dict):
            value = quote.get("quote")

            if isinstance(value, str):
                candidates.append(value)

    if extracted_content:
        sentences = re.split(
            r"(?<=[.!?])\s+",
            extracted_content.strip(),
        )

        candidates.extend(sentences)

        if len(sentences) == 1:
            candidates.append(extracted_content.strip())

    for candidate in candidates:
        quote = re.sub(r"\s+", " ", candidate).strip()

        if len(quote) < 10:
            continue

        quote = quote[:MAX_EVIDENCE_QUOTE_LENGTH]
        normalized_quote = _normalize_text(quote)

        if not normalized_quote or normalized_quote in seen:
            continue

        seen.add(normalized_quote)
        quotes.append(quote)

        if len(quotes) >= 4:
            break

    return quotes


def _prepare_source_summaries(
    source_summaries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Prepare compact source data and retain original content locally."""

    prepared_sources = []
    original_contents = {}

    for source in source_summaries:
        if not isinstance(source, dict):
            continue

        source_id = str(source.get("source_id", "")).strip()

        if not source_id or source_id in original_contents:
            continue

        extracted_content = str(
            source.get("extracted_content", "")
        )

        original_contents[source_id] = extracted_content

        existing_quotes = source.get("evidence_quotes", [])

        if not isinstance(existing_quotes, list):
            existing_quotes = []

        evidence_quotes = _extract_evidence_quotes(
            extracted_content,
            existing_quotes,
        )

        prepared_sources.append(
            {
                "source_id": source_id,
                "title": str(source.get("title", ""))[:200],
                "summary": str(
                    source.get("summary", "")
                )[:MAX_SUMMARY_LENGTH],
                "key_points": _compact_list(
                    source.get("key_points", [])
                    if isinstance(source.get("key_points"), list)
                    else [],
                    max_items=4,
                    max_text_length=MAX_SOURCE_ITEM_LENGTH,
                ),
                "important_claims": _compact_list(
                    source.get("important_claims", [])
                    if isinstance(source.get("important_claims"), list)
                    else [],
                    max_items=4,
                    max_text_length=MAX_SOURCE_ITEM_LENGTH,
                ),
                "evidence_quotes": evidence_quotes,
                "limitations": _compact_list(
                    source.get("limitations", [])
                    if isinstance(source.get("limitations"), list)
                    else [],
                    max_items=3,
                    max_text_length=MAX_SOURCE_ITEM_LENGTH,
                ),
            }
        )

        if len(prepared_sources) >= MAX_SOURCE_SUMMARIES:
            break

    return prepared_sources, original_contents


def _prepare_findings(
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare verified and partially supported findings."""

    prepared = []

    for finding in findings:
        if not isinstance(finding, dict):
            continue

        status = str(
            finding.get("verification_status", "")
        ).lower()

        if status not in {
            "verified",
            "partially_supported",
            "conflicting",
        }:
            continue

        prepared.append(
            {
                "finding": str(
                    finding.get("finding", "")
                )[:MAX_FINDING_LENGTH],
                "explanation": str(
                    finding.get("explanation", "")
                )[:MAX_FINDING_EXPLANATION_LENGTH],
                "verification_status": status,
                "verification_explanation": str(
                    finding.get("verification_explanation", "")
                )[:MAX_VERIFICATION_EXPLANATION_LENGTH],
                "verified_source_ids": (
                    finding.get("verified_source_ids", [])[:5]
                    if isinstance(
                        finding.get("verified_source_ids"), list
                    )
                    else []
                ),
                "unsupported_source_ids": (
                    finding.get("unsupported_source_ids", [])[:5]
                    if isinstance(
                        finding.get("unsupported_source_ids"), list
                    )
                    else []
                ),
                "verification_confidence": finding.get(
                    "verification_confidence"
                ),
            }
        )

        if len(prepared) >= MAX_FINDINGS:
            break

    return prepared


def _prepare_contradictions(
    contradictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Prepare compact contradiction information."""

    prepared = []

    for contradiction in contradictions:
        if not isinstance(contradiction, dict):
            continue

        prepared.append(
            {
                "topic": str(
                    contradiction.get("topic", "")
                )[:MAX_CONTRADICTION_TOPIC_LENGTH],
                "explanation": str(
                    contradiction.get("explanation", "")
                )[:MAX_CONTRADICTION_EXPLANATION_LENGTH],
                "classification": contradiction.get(
                    "classification"
                ),
                "classification_reason": str(
                    contradiction.get("classification_reason", "")
                )[:MAX_CONTRADICTION_REASON_LENGTH],
                "position_a_source_ids": (
                    contradiction.get(
                        "position_a_source_ids", []
                    )[:5]
                    if isinstance(
                        contradiction.get("position_a_source_ids"), list
                    )
                    else []
                ),
                "position_b_source_ids": (
                    contradiction.get(
                        "position_b_source_ids", []
                    )[:5]
                    if isinstance(
                        contradiction.get("position_b_source_ids"), list
                    )
                    else []
                ),
            }
        )

        if len(prepared) >= MAX_CONTRADICTIONS:
            break

    return prepared


def _validate_source_ids(
    source_ids: list[str],
    known_source_ids: set[str],
) -> list[str]:
    """Keep only valid, unique source IDs."""

    return sorted(
        {
            source_id
            for source_id in source_ids
            if source_id in known_source_ids
        }
    )


def _validate_evidence(
    related_source_ids: list[str],
    evidence: list[Any],
    original_contents: dict[str, str],
) -> list[dict[str, str]]:
    """Validate exact quotations against original source content."""

    validated = []
    seen = set()

    for item in evidence:
        source_id = item.source_id

        if source_id not in related_source_ids:
            continue

        original_content = original_contents.get(source_id, "")

        normalized_quote = _normalize_text(item.quote)
        normalized_content = _normalize_text(original_content)

        if len(normalized_quote) < 10:
            continue

        if normalized_quote not in normalized_content:
            continue

        evidence_key = (source_id, normalized_quote)

        if evidence_key in seen:
            continue

        seen.add(evidence_key)

        validated.append(
            {
                "source_id": source_id,
                "quote": item.quote,
            }
        )

    return validated


def _validate_subjects(
    subjects: list[ComparisonSubject],
    original_contents: dict[str, str],
) -> list[dict[str, Any]]:
    """Validate comparison subjects and their source references."""

    known_source_ids = set(original_contents)
    validated = []
    seen_names = set()

    for subject in subjects:
        name_key = subject.name.strip().casefold()

        if name_key in seen_names:
            continue

        source_ids = _validate_source_ids(
            subject.related_source_ids,
            known_source_ids,
        )

        if not source_ids:
            continue

        validated.append(
            {
                "name": subject.name,
                "description": subject.description,
                "related_source_ids": source_ids,
            }
        )

        seen_names.add(name_key)

    return validated


def _validate_evaluation(
    evaluation: ComparisonEvaluation,
    valid_subject_names: set[str],
    original_contents: dict[str, str],
) -> dict[str, Any] | None:
    """Validate one subject's evaluation under a criterion."""

    subject_name = evaluation.subject_name.strip()

    if subject_name.casefold() not in valid_subject_names:
        return None

    known_source_ids = set(original_contents)

    related_source_ids = _validate_source_ids(
        evaluation.related_source_ids,
        known_source_ids,
    )

    if not related_source_ids:
        return None

    evidence = _validate_evidence(
        related_source_ids,
        evaluation.evidence,
        original_contents,
    )

    if not evidence:
        return None

    evidence_source_ids = {
        item["source_id"]
        for item in evidence
    }

    return {
        "subject_name": subject_name,
        "assessment": evaluation.assessment,
        "evidence_strength": evaluation.evidence_strength,
        "context": evaluation.context,
        "related_source_ids": sorted(evidence_source_ids),
        "evidence": evidence,
    }


def _validate_criteria(
    criteria: list[ComparisonCriterion],
    valid_subject_names: set[str],
    original_contents: dict[str, str],
) -> list[dict[str, Any]]:
    """Validate comparison criteria and their evaluations."""

    validated = []
    seen_criteria = set()

    for criterion in criteria:
        criterion_key = criterion.name.strip().casefold()

        if criterion_key in seen_criteria:
            continue

        evaluations = []
        evaluated_subjects = set()

        for evaluation in criterion.evaluations:
            validated_evaluation = _validate_evaluation(
                evaluation,
                valid_subject_names,
                original_contents,
            )

            if validated_evaluation is None:
                continue

            subject_key = validated_evaluation[
                "subject_name"
            ].casefold()

            if subject_key in evaluated_subjects:
                continue

            evaluations.append(validated_evaluation)
            evaluated_subjects.add(subject_key)

        if len(evaluations) < 2:
            continue

        validated.append(
            {
                "name": criterion.name,
                "description": criterion.description,
                "evaluations": evaluations,
            }
        )

        seen_criteria.add(criterion_key)

    return validated


def _validate_scenarios(
    scenarios: list[ComparisonScenario],
    valid_subject_names: set[str],
    original_contents: dict[str, str],
) -> list[dict[str, Any]]:
    """Validate best-fit scenarios and supporting evidence."""

    validated = []

    for scenario in scenarios:
        suitable_subjects = []
        seen_subjects = set()

        for name in scenario.suitable_subjects:
            normalized_name = name.strip().casefold()

            if normalized_name not in valid_subject_names:
                continue

            if normalized_name in seen_subjects:
                continue

            suitable_subjects.append(name)
            seen_subjects.add(normalized_name)

        if not suitable_subjects:
            continue

        known_source_ids = set(original_contents)

        related_source_ids = _validate_source_ids(
            scenario.related_source_ids,
            known_source_ids,
        )

        if not related_source_ids:
            continue

        evidence = _validate_evidence(
            related_source_ids,
            scenario.evidence,
            original_contents,
        )

        if not evidence:
            continue

        evidence_source_ids = sorted(
            {
                item["source_id"]
                for item in evidence
            }
        )

        validated.append(
            {
                "scenario": scenario.scenario,
                "suitable_subjects": suitable_subjects,
                "rationale": scenario.rationale,
                "related_source_ids": evidence_source_ids,
                "evidence": evidence,
            }
        )

    return validated


def _calibrate_comparison_confidence(
    criteria: list[dict[str, Any]],
) -> str:
    """
    Calculate overall confidence from validated comparison evidence.

    The model-provided confidence is deliberately not used here.
    Only validated criteria, source coverage, and evaluation
    evidence strengths contribute to the final confidence.
    """

    if not criteria:
        return "insufficient"

    evaluations = [
        evaluation
        for criterion in criteria
        for evaluation in criterion.get("evaluations", [])
    ]

    if not evaluations:
        return "insufficient"

    evidence_source_ids = {
        evidence["source_id"]
        for evaluation in evaluations
        for evidence in evaluation.get("evidence", [])
    }

    if not evidence_source_ids:
        return "insufficient"

    strength_counts = {
        "strong": 0,
        "moderate": 0,
        "limited": 0,
        "insufficient": 0,
    }

    for evaluation in evaluations:
        strength = evaluation.get("evidence_strength", "insufficient")

        if strength not in strength_counts:
            strength = "insufficient"

        strength_counts[strength] += 1

    total_evaluations = len(evaluations)

    adequate_evaluations = (
        strength_counts["strong"]
        + strength_counts["moderate"]
    )

    strong_ratio = (
        strength_counts["strong"] / total_evaluations
    )

    adequate_ratio = (
        adequate_evaluations / total_evaluations
    )

    criterion_count = len(criteria)
    source_count = len(evidence_source_ids)

    # Strong confidence requires broad source coverage,
    # multiple validated criteria, and consistently strong evidence.
    if (
        criterion_count >= 4
        and source_count >= 5
        and strong_ratio >= 0.80
    ):
        return "strong"

    # Moderate confidence requires multiple validated criteria,
    # sufficient source coverage, and mostly adequate evidence.
    if (
        criterion_count >= 2
        and source_count >= 3
        and adequate_ratio >= 0.60
    ):
        return "moderate"

    # Some valid comparison evidence exists, but its breadth
    # or strength is not sufficient for moderate confidence.
    return "limited"


def _build_empty_result(topic: str) -> dict[str, Any]:
    """Return an empty comparison when sources are unavailable."""

    return {
        "subjects": [],
        "criteria": [],
        "overall_comparison": (
            "There is insufficient source evidence to compare "
            "multiple subjects reliably."
        ),
        "best_fit_scenarios": [],
        "limitations": [
            "Insufficient source information for comparative analysis."
        ],
        "comparison_confidence": "insufficient",
        "subject_count": 0,
        "criterion_count": 0,
        "progress": 95,
        "current_stage": "comparison_analysis_completed",
    }


def analyze_comparison(
    state: dict[str, Any],
) -> dict[str, Any]:
    """Generate an evidence-based comparison from research state."""

    topic = str(state.get("topic", "")).strip()

    if not topic:
        raise ValueError("Research topic is required.")

    source_summaries = state.get("source_summaries", [])

    if not isinstance(source_summaries, list):
        source_summaries = []

    prepared_sources, original_contents = (
        _prepare_source_summaries(source_summaries)
    )

    if not prepared_sources:
        return _build_empty_result(topic)

    verified_findings = state.get("verified_findings", [])

    if not isinstance(verified_findings, list):
        verified_findings = []

    findings = list(verified_findings)

    all_findings = state.get("findings", [])

    if isinstance(all_findings, list):
        existing_finding_texts = {
            str(item.get("finding", "")).strip()
            for item in findings
            if isinstance(item, dict)
        }

        for finding in all_findings:
            if not isinstance(finding, dict):
                continue

            status = str(
                finding.get("verification_status", "")
            ).lower()

            if status not in {
                "partially_supported",
                "conflicting",
            }:
                continue

            finding_text = str(
                finding.get("finding", "")
            ).strip()

            if finding_text in existing_finding_texts:
                continue

            findings.append(finding)
            existing_finding_texts.add(finding_text)

    prepared_findings = _prepare_findings(findings)

    contradictions = state.get("contradictions", [])

    if not isinstance(contradictions, list):
        contradictions = []

    prepared_contradictions = _prepare_contradictions(
        contradictions
    )

    common_themes = state.get("common_themes", [])

    if not isinstance(common_themes, list):
        common_themes = []

    prepared_common_themes = _compact_list(
        common_themes,
        max_items=MAX_COMMON_THEMES,
        max_text_length=MAX_COMMON_THEME_LENGTH,
    )

    prompt = COMPARISON_ANALYSIS_PROMPT.format(
        topic=topic,
        output_language=state.get(
            "output_language",
            "english",
        ),
        findings=json.dumps(
            prepared_findings,
            ensure_ascii=False,
        ),
        source_summaries=json.dumps(
            prepared_sources,
            ensure_ascii=False,
        ),
        contradictions=json.dumps(
            prepared_contradictions,
            ensure_ascii=False,
        ),
        common_themes=json.dumps(
            prepared_common_themes,
            ensure_ascii=False,
        ),
    )

    structured_llm = _get_llm().with_structured_output(
        ComparisonAnalysis,
        method="json_mode",
    )

    analysis = structured_llm.invoke(prompt)

    validated_subjects = _validate_subjects(
        analysis.subjects,
        original_contents,
    )

    valid_subject_names = {
        subject["name"].casefold()
        for subject in validated_subjects
    }

    if len(validated_subjects) < 2:
        return _build_empty_result(topic)

    validated_criteria = _validate_criteria(
        analysis.criteria,
        valid_subject_names,
        original_contents,
    )

    validated_scenarios = _validate_scenarios(
        analysis.best_fit_scenarios,
        valid_subject_names,
        original_contents,
    )

    calibrated_confidence = _calibrate_comparison_confidence(
        validated_criteria
    )

    return {
        "subjects": validated_subjects,
        "criteria": validated_criteria,
        "overall_comparison": analysis.overall_comparison,
        "best_fit_scenarios": validated_scenarios,
        "limitations": analysis.limitations,
        "comparison_confidence": calibrated_confidence,
        "subject_count": len(validated_subjects),
        "criterion_count": len(validated_criteria),
        "progress": 95,
        "current_stage": "comparison_analysis_completed",
    }
