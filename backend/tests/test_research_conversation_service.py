
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.services.research_conversation_service import (
    ResearchConversationService,
)


@pytest.fixture
def service():
    instance = ResearchConversationService(db=MagicMock())
    instance.repository = MagicMock()
    return instance


@pytest.fixture
def identifiers():
    return {
        "project_id": uuid4(),
        "task_id": uuid4(),
        "user_id": uuid4(),
        "conversation_id": uuid4(),
    }


@pytest.fixture
def active_conversation(identifiers):
    return SimpleNamespace(
        id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        title="Research discussion",
        status="active",
    )


def test_create_conversation_normalizes_title(
    service,
    identifiers,
):
    expected = SimpleNamespace(id=uuid4())
    service.repository.create_conversation.return_value = expected

    result = service.create_conversation(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        title="  Research discussion  ",
    )

    assert result is expected

    service.repository.create_conversation.assert_called_once_with(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        title="Research discussion",
    )


def test_create_conversation_empty_title_becomes_none(
    service,
    identifiers,
):
    service.repository.create_conversation.return_value = object()

    service.create_conversation(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        title="   ",
    )

    service.repository.create_conversation.assert_called_once_with(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        title=None,
    )


def test_create_conversation_rejects_long_title(
    service,
    identifiers,
):
    with pytest.raises(ValueError, match="300 characters"):
        service.create_conversation(
            project_id=identifiers["project_id"],
            task_id=identifiers["task_id"],
            user_id=identifiers["user_id"],
            title="x" * 301,
        )

    service.repository.create_conversation.assert_not_called()


def test_list_conversations_uses_default_pagination(
    service,
    identifiers,
):
    expected = ([], 0)
    service.repository.list_conversations.return_value = expected

    result = service.list_conversations(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
    )

    assert result == expected

    service.repository.list_conversations.assert_called_once_with(
        project_id=identifiers["project_id"],
        task_id=identifiers["task_id"],
        user_id=identifiers["user_id"],
        offset=0,
        limit=20,
    )


@pytest.mark.parametrize(
    ("offset", "limit"),
    [
        (-1, 20),
        (0, 0),
        (0, 101),
    ],
)
def test_list_conversations_rejects_invalid_pagination(
    service,
    identifiers,
    offset,
    limit,
):
    with pytest.raises(ValueError):
        service.list_conversations(
            project_id=identifiers["project_id"],
            task_id=identifiers["task_id"],
            user_id=identifiers["user_id"],
            offset=offset,
            limit=limit,
        )

    service.repository.list_conversations.assert_not_called()


def test_get_conversation_returns_owned_conversation(
    service,
    identifiers,
    active_conversation,
):
    service.repository.get_conversation.return_value = active_conversation

    result = service.get_conversation(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
    )

    assert result is active_conversation

    service.repository.get_conversation.assert_called_once_with(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        task_id=None,
    )


def test_get_conversation_rejects_unowned_conversation(
    service,
    identifiers,
):
    service.repository.get_conversation.return_value = None

    with pytest.raises(LookupError, match="Conversation not found"):
        service.get_conversation(
            conversation_id=identifiers["conversation_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
        )


def test_get_conversation_detail_returns_messages_and_total(
    service,
    identifiers,
    active_conversation,
):
    messages = [SimpleNamespace(content="First message")]
    service.repository.get_conversation.return_value = active_conversation
    service.repository.list_messages.return_value = (messages, 1)

    conversation, result_messages, total = (
        service.get_conversation_detail(
            conversation_id=identifiers["conversation_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
        )
    )

    assert conversation is active_conversation
    assert result_messages == messages
    assert total == 1

    service.repository.list_messages.assert_called_once_with(
        conversation_id=active_conversation.id,
        offset=0,
        limit=50,
    )


def test_save_message_pair_normalizes_content(
    service,
    identifiers,
    active_conversation,
):
    expected_pair = (object(), object())
    service.repository.get_conversation.return_value = active_conversation
    service.repository.create_message_pair.return_value = expected_pair

    result = service.save_message_pair(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        question="  What are the findings?  ",
        answer="  The findings support the hypothesis.  ",
    )

    assert result == expected_pair

    service.repository.create_message_pair.assert_called_once_with(
        conversation_id=active_conversation.id,
        user_content="What are the findings?",
        assistant_content="The findings support the hypothesis.",
        citations=None,
        assistant_metadata=None,
    )


def test_save_message_pair_preserves_citations_and_metadata(
    service,
    identifiers,
    active_conversation,
):
    citations = [{"chunk_id": str(uuid4()), "quote": "Evidence"}]
    metadata = {"insufficient_evidence": False}

    service.repository.get_conversation.return_value = active_conversation

    service.save_message_pair(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        question="Explain the evidence.",
        answer="The evidence supports this conclusion.",
        citations=citations,
        assistant_metadata=metadata,
    )

    service.repository.create_message_pair.assert_called_once_with(
        conversation_id=active_conversation.id,
        user_content="Explain the evidence.",
        assistant_content="The evidence supports this conclusion.",
        citations=citations,
        assistant_metadata=metadata,
    )


def test_save_message_pair_rejects_archived_conversation(
    service,
    identifiers,
    active_conversation,
):
    active_conversation.status = "archived"
    service.repository.get_conversation.return_value = active_conversation

    with pytest.raises(ValueError, match="Archived conversations"):
        service.save_message_pair(
            conversation_id=identifiers["conversation_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
            question="A valid question",
            answer="A valid answer",
        )

    service.repository.create_message_pair.assert_not_called()


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        (" ", "A valid answer"),
        ("x" * 2001, "A valid answer"),
        ("A valid question", " "),
        ("A valid question", "x" * 30001),
    ],
)
def test_save_message_pair_rejects_invalid_content(
    service,
    identifiers,
    active_conversation,
    question,
    answer,
):
    service.repository.get_conversation.return_value = active_conversation

    with pytest.raises(ValueError):
        service.save_message_pair(
            conversation_id=identifiers["conversation_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
            question=question,
            answer=answer,
        )

    service.repository.create_message_pair.assert_not_called()


def test_update_conversation_rejects_invalid_status(
    service,
    identifiers,
):
    with pytest.raises(ValueError, match="Status must be"):
        service.update_conversation(
            conversation_id=identifiers["conversation_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
            status="deleted",
        )

    service.repository.get_conversation.assert_not_called()


def test_update_conversation_updates_title_and_status(
    service,
    identifiers,
    active_conversation,
):
    service.repository.get_conversation.return_value = active_conversation
    service.repository.update_conversation.return_value = active_conversation

    result = service.update_conversation(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
        title="  Updated title  ",
        status="archived",
    )

    assert result is active_conversation

    service.repository.update_conversation.assert_called_once_with(
        active_conversation,
        title="Updated title",
        status="archived",
    )


def test_delete_conversation_requires_ownership(
    service,
    identifiers,
    active_conversation,
):
    service.repository.get_conversation.return_value = active_conversation

    service.delete_conversation(
        conversation_id=identifiers["conversation_id"],
        project_id=identifiers["project_id"],
        user_id=identifiers["user_id"],
    )

    service.repository.delete_conversation.assert_called_once_with(
        active_conversation
    )


def test_delete_conversation_rejects_unowned_conversation(
    service,
    identifiers,
):
    service.repository.get_conversation.return_value = None

    with pytest.raises(LookupError, match="Conversation not found"):
        service.delete_conversation(
            conversation_id=identifiers["conversation_id"],
            project_id=identifiers["project_id"],
            user_id=identifiers["user_id"],
        )

    service.repository.delete_conversation.assert_not_called()
