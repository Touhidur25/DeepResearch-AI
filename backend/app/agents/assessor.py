
from typing import Any
from urllib.parse import urlsplit

from langchain_groq import ChatGroq

from app.core.config import settings
from app.graphs.state import ResearchState
from app.prompts.source_assessment import (
    SOURCE_ASSESSMENT_PROMPT,
)
from app.schemas.source_assessment import (
    SourceAssessmentBatch,
)


MAX_CONTENT_LENGTH = 2500


def _get_domain_signals(url: str) -> dict[str, Any]:
    """
    Extract basic domain signals.
    These signals do not prove source credibility.
    """

    hostname = (urlsplit(url).hostname or "").lower()

    if hostname.startswith("www."):
        hostname = hostname[4:]

    if not hostname:
        return {
            "domain": "",
            "domain_signals": [],
        }

    signals = []

    domain_indicators = {
        ".gov": "government_domain_indicator",
        ".edu": "educational_domain_indicator",
        ".org": "organization_domain_indicator",
        ".ac.uk": "academic_domain_indicator",
        ".edu.au": "academic_domain_indicator",
        ".gov.uk": "government_domain_indicator",
        ".gov.bd": "government_domain_indicator",
        ".ac.bd": "academic_domain_indicator",
        ".edu.bd": "educational_domain_indicator",
    }

    for suffix, indicator in domain_indicators.items():
        if hostname.endswith(suffix):
            signals.append(indicator)

    return {
        "domain": hostname,
        "domain_signals": list(set(signals)),
    }


def _calculate_credibility_score(
    relevance_score: float,
    authority_score: float,
    content_quality_score: float,
    evidence_quality_score: float,
) -> float:
    """
    Calculate a weighted heuristic score.
    This is not a probability of factual correctness.
    """

    score = (
        relevance_score * 0.30
        + authority_score * 0.30
        + content_quality_score * 0.20
        + evidence_quality_score * 0.20
    )

    return round(score, 4)


def _get_credibility_band(score: float) -> str:
    if score >= 0.80:
        return "high"

    if score >= 0.60:
        return "moderate"

    if score >= 0.40:
        return "limited"

    return "low"


def assess_research_sources(
    state: ResearchState,
) -> dict[str, Any]:
    """
    Classify and assess sources one at a time
    using Groq JSON mode.
    """

    sources = state.get("processed_sources") or []

    if not sources:
        raise ValueError(
            "No processed sources are available for assessment."
        )

    api_key = settings.GROQ_API_KEY.strip()

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    llm = ChatGroq(
        api_key=api_key,
        model=settings.GROQ_MODEL,
        temperature=0.1,
        max_retries=2,
    )

    structured_llm = llm.with_structured_output(
        SourceAssessmentBatch,
        method="json_mode",
    )

    assessment_chain = (
        SOURCE_ASSESSMENT_PROMPT | structured_llm
    )

    topic = state.get("topic", "")

    research_questions = (
        state.get("research_questions") or []
    )[:3]

    subtopics = (
        state.get("subtopics") or []
    )[:3]

    assessed_sources = []

    for source in sources:
        source_id = source.get("source_id")

        if not source_id:
            raise ValueError(
                "A processed source is missing its source_id."
            )

        url = source.get("url", "")
        domain_info = _get_domain_signals(url)

        source_input = {
            "source_id": source_id,
            "title": source.get("title", ""),
            "url": url,
            "domain": domain_info["domain"],
            "domain_signals": domain_info["domain_signals"],
            "extraction_status": source.get(
                "extraction_status",
                "unknown",
            ),
            "content": (
                source.get("extracted_content", "")[
                    :MAX_CONTENT_LENGTH
                ]
            ),
        }

        result = assessment_chain.invoke(
            {
                "topic": topic,
                "research_questions": research_questions,
                "subtopics": subtopics,
                "sources": [source_input],
            }
        )

        if len(result.assessments) != 1:
            raise ValueError(
                "Expected exactly one source assessment "
                f"for source {source_id}."
            )

        assessment = result.assessments[0]

        if assessment.source_id != source_id:
            raise ValueError(
                "Source assessment ID mismatch. "
                f"Expected {source_id}, "
                f"received {assessment.source_id}."
            )

        credibility_score = _calculate_credibility_score(
            relevance_score=assessment.relevance_score,
            authority_score=assessment.authority_score,
            content_quality_score=assessment.content_quality_score,
            evidence_quality_score=assessment.evidence_quality_score,
        )

        assessed_sources.append(
            {
                **source,
                "source_category": assessment.category,
                "publisher_type": assessment.publisher_type,
                "domain": domain_info["domain"],
                "domain_signals": domain_info["domain_signals"],
                "relevance_score": assessment.relevance_score,
                "authority_score": assessment.authority_score,
                "content_quality_score": (
                    assessment.content_quality_score
                ),
                "evidence_quality_score": (
                    assessment.evidence_quality_score
                ),
                "credibility_score": credibility_score,
                "credibility_band": _get_credibility_band(
                    credibility_score
                ),
                "assessment_reasons": (
                    assessment.assessment_reasons
                ),
                "limitations": assessment.limitations,
                "assessment_method": "llm_weighted_heuristic",
                "assessment_status": "success",
            }
        )

    assessed_sources.sort(
        key=lambda source: (
            source["credibility_score"],
            source.get("score", 0),
        ),
        reverse=True,
    )

    return {
        "assessed_sources": assessed_sources,
        "source_assessment_count": len(assessed_sources),
        "source_categories": sorted(
            {
                source["source_category"]
                for source in assessed_sources
            }
        ),
    }
