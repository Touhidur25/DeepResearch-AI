
import uuid

import pytest

from app.services.research_chunking_service import (
    ResearchChunkingService,
)


TASK_ID = str(uuid.uuid4())

SOURCE = {
    "source_id": "source-1",
    "title": "AI Research",
    "url": "https://example.com/ai",
    "source_category": "academic",
    "credibility_score": 0.9,
    "extracted_content": (
        "Artificial intelligence is used in research. "
        "Machine learning supports data analysis."
    ),
}


@pytest.fixture
def service():
    return ResearchChunkingService(
        chunk_size=100,
        chunk_overlap=20,
    )


def test_build_source_chunks(service):
    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [SOURCE],
            "verified_findings": [],
        },
    )

    assert len(chunks) >= 1

    chunk = chunks[0]

    assert chunk["task_id"] == TASK_ID
    assert chunk["source_id"] == "source-1"
    assert chunk["chunk_type"] == "source_content"
    assert chunk["content"]
    assert chunk["content_hash"]
    assert chunk["chunk_metadata"]["title"] == "AI Research"
    assert chunk["chunk_metadata"]["url"] == SOURCE["url"]


def test_build_verified_finding_chunk(service):
    quote = "Artificial intelligence is used in research."

    finding = {
        "finding": "AI is used in research.",
        "explanation": "The source directly supports this claim.",
        "verification_status": "verified",
        "verified_source_ids": ["source-1"],
        "verification_confidence": "high",
        "evidence": [
            {
                "source_id": "source-1",
                "quote": quote,
            }
        ],
    }

    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    finding_chunks = [
        chunk
        for chunk in chunks
        if chunk["chunk_type"] == "verified_finding"
    ]

    assert len(finding_chunks) == 1

    chunk = finding_chunks[0]

    assert "AI is used in research." in chunk["content"]
    assert quote in chunk["content"]
    assert chunk["chunk_metadata"]["verification_status"] == "verified"
    assert chunk["chunk_metadata"]["evidence_quote"] == quote


def test_unverified_findings_are_not_indexed(service):
    finding = {
        "finding": "Unsupported claim",
        "verification_status": "unsupported",
        "verified_source_ids": [],
        "evidence": [],
    }

    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert all(
        chunk["chunk_type"] != "verified_finding"
        for chunk in chunks
    )


def test_invalid_evidence_quote_is_rejected(service):
    finding = {
        "finding": "AI claim",
        "verification_status": "verified",
        "verified_source_ids": ["source-1"],
        "evidence": [
            {
                "source_id": "source-1",
                "quote": "This quote does not exist in the source.",
            }
        ],
    }

    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert not [
        chunk
        for chunk in chunks
        if chunk["chunk_type"] == "verified_finding"
    ]


def test_unknown_source_evidence_is_rejected(service):
    finding = {
        "finding": "AI claim",
        "verification_status": "verified",
        "verified_source_ids": ["unknown-source"],
        "evidence": [
            {
                "source_id": "unknown-source",
                "quote": "Some evidence",
            }
        ],
    }

    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [SOURCE],
            "verified_findings": [finding],
        },
    )

    assert not [
        chunk
        for chunk in chunks
        if chunk["chunk_type"] == "verified_finding"
    ]


def test_multiple_findings_have_unique_chunk_indexes(service):
    quote = "Artificial intelligence is used in research."

    findings = [
        {
            "finding": f"Finding {index}",
            "verification_status": "verified",
            "verified_source_ids": ["source-1"],
            "evidence": [
                {
                    "source_id": "source-1",
                    "quote": quote,
                }
            ],
        }
        for index in range(3)
    ]

    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [SOURCE],
            "verified_findings": findings,
        },
    )

    indexes = [
        chunk["chunk_index"]
        for chunk in chunks
        if chunk["chunk_type"] == "verified_finding"
    ]

    assert indexes == [0, 1, 2]


def test_chunking_preserves_bangla_text(service):
    text = (
        "কৃত্রিম বুদ্ধিমত্তা গবেষণায় গুরুত্বপূর্ণ ভূমিকা রাখে। "
        "মেশিন লার্নিং তথ্য বিশ্লেষণে সাহায্য করে।"
    )

    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [
                {
                    **SOURCE,
                    "extracted_content": text,
                }
            ],
            "verified_findings": [],
        },
    )

    combined_content = " ".join(
        chunk["content"]
        for chunk in chunks
    )

    assert "কৃত্রিম বুদ্ধিমত্তা" in combined_content
    assert "মেশিন লার্নিং" in combined_content


def test_empty_research_result_returns_no_chunks(service):
    chunks = service.build_chunks(
        TASK_ID,
        {
            "source_summaries": [],
            "verified_findings": [],
        },
    )

    assert chunks == []


def test_invalid_chunk_configuration():
    with pytest.raises(ValueError):
        ResearchChunkingService(chunk_size=0)

    with pytest.raises(ValueError):
        ResearchChunkingService(
            chunk_size=100,
            chunk_overlap=100,
        )


def test_chunk_hash_is_deterministic(service):
    first = service._calculate_hash("Research content")
    second = service._calculate_hash("Research content")

    assert first == second
