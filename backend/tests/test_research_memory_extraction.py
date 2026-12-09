
import uuid

import pytest

from app.services.research_memory_extraction_service import (
    ResearchMemoryExtractionService,
)


PROJECT_ID = str(uuid.uuid4())
TASK_ID = str(uuid.uuid4())

SOURCE = {
    "source_id": "source-1",
    "title": "AI Research",
    "url": "https://example.com/ai",
    "source_category": "academic",
    "extracted_content": (
        "Artificial intelligence is widely used in scientific research. "
        "Machine learning supports data analysis."
    ),
}

VERIFIED_FINDING = {
    "finding": "AI is widely used in scientific research.",
    "explanation": "The original source directly supports this finding.",
    "verification_status": "verified",
    "verified_source_ids": ["source-1"],
    "verification_confidence": "high",
    "evidence": [
        {
            "source_id": "source-1",
            "quote": (
                "Artificial intelligence is widely used "
                "in scientific research."
            ),
        }
    ],
}


@pytest.fixture
def service():
    return ResearchMemoryExtractionService()


def test_extract_verified_finding(service):
    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [VERIFIED_FINDING],
        },
    )

    findings = [
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    ]

    assert len(findings) == 1

    memory = findings[0]

    assert memory["project_id"] == PROJECT_ID
    assert memory["task_id"] == TASK_ID
    assert "AI is widely used in scientific research." in memory["content"]
    assert memory["confidence"] == 0.85
    assert memory["source_references"][0]["source_id"] == "source-1"
    assert memory["source_references"][0]["quote"] == (
        "Artificial intelligence is widely used "
        "in scientific research."
    )
    assert memory["memory_metadata"]["verification_status"] == "verified"


def test_unverified_finding_is_not_saved(service):
    finding = {
        **VERIFIED_FINDING,
        "verification_status": "unsupported",
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert not [
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    ]


def test_finding_without_verified_source_ids_is_rejected(service):
    finding = {
        **VERIFIED_FINDING,
        "verified_source_ids": [],
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert not [
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    ]


def test_invalid_evidence_quote_is_rejected(service):
    finding = {
        **VERIFIED_FINDING,
        "evidence": [
            {
                "source_id": "source-1",
                "quote": "This quote does not exist in the source.",
            }
        ],
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert not [
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    ]


def test_unknown_source_evidence_is_rejected(service):
    finding = {
        **VERIFIED_FINDING,
        "verified_source_ids": ["unknown-source"],
        "evidence": [
            {
                "source_id": "unknown-source",
                "quote": "Some evidence.",
            }
        ],
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert not [
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    ]


def test_evidence_from_unverified_source_is_rejected(service):
    finding = {
        **VERIFIED_FINDING,
        "verified_source_ids": ["source-2"],
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert not [
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    ]


def test_multiple_valid_evidence_references_are_preserved(service):
    second_source = {
        **SOURCE,
        "source_id": "source-2",
        "title": "Second AI Research",
        "url": "https://example.com/second",
    }

    second_quote = "Machine learning supports data analysis."

    finding = {
        **VERIFIED_FINDING,
        "verified_source_ids": ["source-1", "source-2"],
        "evidence": [
            VERIFIED_FINDING["evidence"][0],
            {
                "source_id": "source-2",
                "quote": second_quote,
            },
        ],
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [
                SOURCE,
                second_source,
            ],
            "verified_findings": [finding],
        },
    )

    finding_memory = next(
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    )

    assert len(finding_memory["source_references"]) == 2

    source_ids = {
        reference["source_id"]
        for reference in finding_memory["source_references"]
    }

    assert source_ids == {"source-1", "source-2"}


def test_duplicate_evidence_references_are_removed(service):
    quote = VERIFIED_FINDING["evidence"][0]["quote"]

    finding = {
        **VERIFIED_FINDING,
        "evidence": [
            {
                "source_id": "source-1",
                "quote": quote,
            },
            {
                "source_id": "source-1",
                "quote": quote,
            },
        ],
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    finding_memory = next(
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    )

    assert len(finding_memory["source_references"]) == 1


def test_explicit_conclusion_requires_verified_evidence(service):
    result = {
        "source_summaries": [SOURCE],
        "verified_findings": [VERIFIED_FINDING],
        "overall_conclusion": "AI is important in scientific research.",
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result=result,
    )

    conclusions = [
        memory
        for memory in memories
        if memory["memory_type"] == "conclusion"
    ]

    assert len(conclusions) == 1
    assert "AI is important in scientific research." in conclusions[0]["content"]
    assert conclusions[0]["source_references"]


def test_conclusion_without_verified_findings_is_rejected(service):
    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [SOURCE],
            "verified_findings": [],
            "overall_conclusion": "An unsupported conclusion.",
        },
    )

    assert not [
        memory
        for memory in memories
        if memory["memory_type"] == "conclusion"
    ]


def test_research_topic_creates_context_memory(service):
    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={},
        task_topic="Artificial Intelligence in Healthcare",
    )

    contexts = [
        memory
        for memory in memories
        if memory["memory_type"] == "context"
    ]

    assert len(contexts) == 1
    assert "Artificial Intelligence in Healthcare" in contexts[0]["content"]
    assert contexts[0]["confidence"] == 1.0


def test_missing_research_topic_creates_no_context_memory(service):
    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={},
    )

    assert not [
        memory
        for memory in memories
        if memory["memory_type"] == "context"
    ]


def test_unanswered_questions_create_open_question_memories(service):
    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "unanswered_questions": [
                "How does AI affect scientific productivity?",
                "What are the limitations of current models?",
            ]
        },
    )

    questions = [
        memory
        for memory in memories
        if memory["memory_type"] == "open_question"
    ]

    assert len(questions) == 2
    assert all(
        memory["confidence"] == 0.5
        for memory in questions
    )


def test_duplicate_open_questions_are_removed(service):
    question = "What are the limitations of AI?"

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "unanswered_questions": [
                question,
                question,
                f"  {question}  ",
            ]
        },
    )

    questions = [
        memory
        for memory in memories
        if memory["memory_type"] == "open_question"
    ]

    assert len(questions) == 1


def test_duplicate_memory_content_is_removed(service):
    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "unanswered_questions": [
                "What is AI?",
                "  What is AI?  ",
            ]
        },
    )

    hashes = [
        memory["content_hash"]
        for memory in memories
    ]

    assert len(hashes) == len(set(hashes))


def test_content_hash_is_deterministic(service):
    first = service._calculate_hash("Research content")
    second = service._calculate_hash("Research content")

    assert first == second


def test_content_hash_ignores_case_and_extra_whitespace(service):
    first = service._calculate_hash("Research   Content")
    second = service._calculate_hash("research content")

    assert first == second


def test_numeric_confidence_is_normalized(service):
    assert service._confidence_to_float(0.75) == 0.75
    assert service._confidence_to_float(1.5) == 1.0
    assert service._confidence_to_float(-0.5) == 0.0


def test_string_confidence_is_normalized(service):
    assert service._confidence_to_float("high") == 0.85
    assert service._confidence_to_float("medium") == 0.65
    assert service._confidence_to_float("unknown") == 0.0


def test_invalid_research_result_raises_error(service):
    with pytest.raises(
        ValueError,
        match="research_result must be a dictionary",
    ):
        service.extract_memories(
            project_id=PROJECT_ID,
            task_id=TASK_ID,
            research_result=[],
        )


def test_empty_research_result_returns_no_memories(service):
    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={},
    )

    assert memories == []


def test_bangla_evidence_is_preserved(service):
    bangla_source = {
        "source_id": "bangla-source",
        "title": "বাংলা গবেষণা",
        "url": "https://example.com/bangla",
        "source_category": "academic",
        "extracted_content": (
            "কৃত্রিম বুদ্ধিমত্তা গবেষণায় গুরুত্বপূর্ণ ভূমিকা রাখে।"
        ),
    }

    quote = "কৃত্রিম বুদ্ধিমত্তা গবেষণায় গুরুত্বপূর্ণ ভূমিকা রাখে।"

    finding = {
        "finding": "গবেষণায় কৃত্রিম বুদ্ধিমত্তার ভূমিকা গুরুত্বপূর্ণ।",
        "verification_status": "verified",
        "verified_source_ids": ["bangla-source"],
        "verification_confidence": "high",
        "evidence": [
            {
                "source_id": "bangla-source",
                "quote": quote,
            }
        ],
    }

    memories = service.extract_memories(
        project_id=PROJECT_ID,
        task_id=TASK_ID,
        research_result={
            "source_summaries": [bangla_source],
            "verified_findings": [finding],
        },
    )

    finding_memory = next(
        memory
        for memory in memories
        if memory["memory_type"] == "finding"
    )

    assert quote in finding_memory["source_references"][0]["quote"]
    assert "গবেষণায় কৃত্রিম বুদ্ধিমত্তার ভূমিকা" in finding_memory["content"]
