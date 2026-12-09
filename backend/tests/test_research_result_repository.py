
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.repositories.research_result_repository import (
    ResearchResultRepository,
)


def _follow_up_result_payload():
    return {
        "topic": "Long-term AI impact",
        "is_follow_up": True,
        "follow_up_comparison": {
            "new_findings": [
                {
                    "finding": "AI improves industrial automation.",
                    "evidence": [
                        {
                            "source_id": "source-1",
                            "quote": "AI improves industrial automation.",
                        }
                    ],
                }
            ],
            "conclusion_assessments": [
                {
                    "original_conclusion": "AI adoption is increasing.",
                    "status": "supported",
                    "explanation": "New evidence supports the conclusion.",
                    "related_findings": [],
                }
            ],
            "remaining_questions": [
                "What are the long-term effects?"
            ],
            "overall_summary": "The follow-up supports the original conclusion.",
            "limitations": [],
        },
        "follow_up_comparison_completed": True,
        "follow_up_comparison_error": "",
    }


def test_create_or_update_persists_follow_up_comparison():
    db = MagicMock()
    db.scalar.return_value = None

    repository = ResearchResultRepository(db)
    task_id = uuid.uuid4()
    payload = _follow_up_result_payload()

    result = repository.create_or_update(
        task_id=task_id,
        result=payload,
    )

    assert result.task_id == task_id
    assert result.result == payload
    assert (
        result.result["follow_up_comparison"]
        == payload["follow_up_comparison"]
    )
    assert result.result["follow_up_comparison_completed"] is True

    db.add.assert_called_once_with(result)


def test_create_or_update_preserves_comparison_when_updating():
    db = MagicMock()

    task_id = uuid.uuid4()
    existing = SimpleNamespace(
        task_id=task_id,
        result={"topic": "Old result"},
    )
    db.scalar.return_value = existing

    repository = ResearchResultRepository(db)
    payload = _follow_up_result_payload()

    result = repository.create_or_update(
        task_id=task_id,
        result=payload,
    )

    assert result is existing
    assert result.result == payload
    assert "follow_up_comparison" in result.result

    db.add.assert_not_called()


def test_get_by_task_returns_persisted_comparison():
    db = MagicMock()

    task_id = uuid.uuid4()
    payload = _follow_up_result_payload()

    existing = SimpleNamespace(
        task_id=task_id,
        result=payload,
    )
    db.scalar.return_value = existing

    repository = ResearchResultRepository(db)

    result = repository.get_by_task(task_id)

    assert result is existing
    assert (
        result.result["follow_up_comparison"]
        == payload["follow_up_comparison"]
    )


def test_get_by_task_returns_none_when_result_missing():
    db = MagicMock()
    db.scalar.return_value = None

    repository = ResearchResultRepository(db)

    result = repository.get_by_task(uuid.uuid4())

    assert result is None
