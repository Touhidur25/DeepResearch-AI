
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.schemas.follow_up_research import FollowUpResearchCreate
from app.services.follow_up_research_service import (
    FollowUpOriginalTaskNotCompletedError,
    FollowUpOriginalTaskNotFoundError,
    FollowUpProjectNotFoundError,
    FollowUpResearchResultNotFoundError,
    FollowUpResearchService,
)
from app.services.research_task_dispatch_service import TaskDispatchError


PROJECT_ID = "11111111-1111-4111-8111-111111111111"
USER_ID = "22222222-2222-4222-8222-222222222222"
ORIGINAL_TASK_ID = "33333333-3333-4333-8333-333333333333"
FOLLOW_UP_TASK_ID = "44444444-4444-4444-8444-444444444444"


@pytest.fixture
def service():
    db = MagicMock()

    instance = FollowUpResearchService(db)

    instance.project_repository = MagicMock()
    instance.task_repository = MagicMock()
    instance.follow_up_repository = MagicMock()
    instance.dispatch_service = MagicMock()

    instance.project_repository.get_by_id.return_value = (
        SimpleNamespace(id=PROJECT_ID)
    )

    instance.task_repository.get_by_id.return_value = (
        SimpleNamespace(
            id=ORIGINAL_TASK_ID,
            project_id=PROJECT_ID,
            status="completed",
            depth="advanced",
            mode="deep",
            output_language="bangla",
            max_sources=35,
        )
    )

    db.scalar.return_value = SimpleNamespace(
        task_id=ORIGINAL_TASK_ID,
        result={"summary": "Original research result"},
    )

    follow_up = SimpleNamespace(
        id="55555555-5555-4555-8555-555555555555",
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        follow_up_task_id=FOLLOW_UP_TASK_ID,
        question="Explore another research direction",
    )

    follow_up_task = SimpleNamespace(
        id=FOLLOW_UP_TASK_ID,
        status="pending",
    )

    instance.follow_up_repository.create_follow_up.return_value = (
        follow_up,
        follow_up_task,
    )

    instance.dispatch_service.queue_task.return_value = (
        SimpleNamespace(
            id=FOLLOW_UP_TASK_ID,
            status="queued",
        )
    )

    return instance


def make_request(**overrides):
    payload = {
        "question": "Explore another research direction",
    }

    payload.update(overrides)

    return FollowUpResearchCreate(**payload)


def test_create_follow_up_success(service):
    follow_up, queued_task = service.create_follow_up(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        user_id=USER_ID,
        follow_up_data=make_request(),
    )

    assert follow_up.follow_up_task_id == FOLLOW_UP_TASK_ID
    assert queued_task.status == "queued"

    service.project_repository.get_by_id.assert_called_once_with(
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )

    service.task_repository.get_by_id.assert_called_once_with(
        task_id=ORIGINAL_TASK_ID,
        project_id=PROJECT_ID,
    )

    service.follow_up_repository.create_follow_up.assert_called_once()

    service.dispatch_service.queue_task.assert_called_once_with(
        task_id=FOLLOW_UP_TASK_ID,
        project_id=PROJECT_ID,
        user_id=USER_ID,
    )


def test_create_follow_up_rejects_unowned_project(service):
    service.project_repository.get_by_id.return_value = None

    with pytest.raises(FollowUpProjectNotFoundError):
        service.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            user_id=USER_ID,
            follow_up_data=make_request(),
        )

    service.task_repository.get_by_id.assert_not_called()
    service.follow_up_repository.create_follow_up.assert_not_called()
    service.dispatch_service.queue_task.assert_not_called()


def test_create_follow_up_rejects_missing_original_task(service):
    service.task_repository.get_by_id.return_value = None

    with pytest.raises(FollowUpOriginalTaskNotFoundError):
        service.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            user_id=USER_ID,
            follow_up_data=make_request(),
        )

    service.follow_up_repository.create_follow_up.assert_not_called()
    service.dispatch_service.queue_task.assert_not_called()


@pytest.mark.parametrize(
    "status",
    ["pending", "queued", "running", "failed", "cancelled"],
)
def test_create_follow_up_rejects_incomplete_original_task(
    service,
    status,
):
    original_task = service.task_repository.get_by_id.return_value
    original_task.status = status

    with pytest.raises(FollowUpOriginalTaskNotCompletedError):
        service.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            user_id=USER_ID,
            follow_up_data=make_request(),
        )

    service.follow_up_repository.create_follow_up.assert_not_called()
    service.dispatch_service.queue_task.assert_not_called()


def test_create_follow_up_rejects_missing_research_result(service):
    service.db.scalar.return_value = None

    with pytest.raises(FollowUpResearchResultNotFoundError):
        service.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            user_id=USER_ID,
            follow_up_data=make_request(),
        )

    service.follow_up_repository.create_follow_up.assert_not_called()
    service.dispatch_service.queue_task.assert_not_called()


def test_create_follow_up_inherits_original_task_settings(service):
    service.create_follow_up(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        user_id=USER_ID,
        follow_up_data=make_request(),
    )

    call_kwargs = (
        service.follow_up_repository.create_follow_up.call_args.kwargs
    )

    assert call_kwargs["depth"] == "advanced"
    assert call_kwargs["mode"] == "deep"
    assert call_kwargs["output_language"] == "bangla"
    assert call_kwargs["max_sources"] == 35


def test_create_follow_up_accepts_overridden_settings(service):
    service.create_follow_up(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
        user_id=USER_ID,
        follow_up_data=make_request(
            question="Investigate a different research direction",
            depth="expert",
            mode="quick",
            output_language="english",
            max_sources=50,
            additional_instructions="Focus on recent studies.",
        ),
    )

    call_kwargs = (
        service.follow_up_repository.create_follow_up.call_args.kwargs
    )

    assert call_kwargs["depth"] == "expert"
    assert call_kwargs["mode"] == "quick"
    assert call_kwargs["output_language"] == "english"
    assert call_kwargs["max_sources"] == 50
    assert (
        call_kwargs["additional_instructions"]
        == "Focus on recent studies."
    )


def test_create_follow_up_propagates_dispatch_failure(service):
    service.dispatch_service.queue_task.side_effect = TaskDispatchError(
        "Unable to dispatch research task."
    )

    with pytest.raises(TaskDispatchError):
        service.create_follow_up(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
            user_id=USER_ID,
            follow_up_data=make_request(),
        )

    service.follow_up_repository.create_follow_up.assert_called_once()
    service.dispatch_service.queue_task.assert_called_once()


def test_get_follow_up_uses_project_scope(service):
    expected = SimpleNamespace(
        follow_up_task_id=FOLLOW_UP_TASK_ID,
    )

    service.follow_up_repository.get_by_follow_up_task.return_value = (
        expected
    )

    result = service.get_follow_up(
        project_id=PROJECT_ID,
        follow_up_task_id=FOLLOW_UP_TASK_ID,
    )

    assert result is expected

    service.follow_up_repository.get_by_follow_up_task.assert_called_once_with(
        follow_up_task_id=FOLLOW_UP_TASK_ID,
        project_id=PROJECT_ID,
    )


def test_get_follow_ups_for_task_rejects_missing_original_task(service):
    service.task_repository.get_by_id.return_value = None

    with pytest.raises(FollowUpOriginalTaskNotFoundError):
        service.get_follow_ups_for_task(
            project_id=PROJECT_ID,
            original_task_id=ORIGINAL_TASK_ID,
        )

    service.follow_up_repository.get_by_original_task.assert_not_called()


def test_get_follow_ups_for_task_returns_repository_results(service):
    expected = [
        SimpleNamespace(
            follow_up_task_id=FOLLOW_UP_TASK_ID,
        )
    ]

    service.follow_up_repository.get_by_original_task.return_value = (
        expected
    )

    result = service.get_follow_ups_for_task(
        project_id=PROJECT_ID,
        original_task_id=ORIGINAL_TASK_ID,
    )

    assert result == expected

    service.follow_up_repository.get_by_original_task.assert_called_once_with(
        original_task_id=ORIGINAL_TASK_ID,
        project_id=PROJECT_ID,
    )
