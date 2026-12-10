
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.repositories.research_conversation_repository import (
    ResearchConversationRepository,
)


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def repository(db):
    return ResearchConversationRepository(db)


@pytest.fixture
def conversation():
    return SimpleNamespace(
        id=uuid4(),
        project_id=uuid4(),
        task_id=uuid4(),
        user_id=uuid4(),
        status="active",
        title="Research discussion",
    )


def test_create_conversation_persists_and_refreshes(
    repository,
    db,
):
    db.refresh.side_effect = lambda instance: None

    result = repository.create_conversation(
        project_id=uuid4(),
        task_id=uuid4(),
        user_id=uuid4(),
        title="Research discussion",
    )

    assert result is not None
    db.add.assert_called_once_with(result)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(result)


def test_create_conversation_rolls_back_on_failure(
    repository,
    db,
):
    db.commit.side_effect = RuntimeError("Database failure")

    with pytest.raises(RuntimeError, match="Database failure"):
        repository.create_conversation(
            project_id=uuid4(),
            task_id=uuid4(),
            user_id=uuid4(),
        )

    db.rollback.assert_called_once()


def test_get_conversation_returns_matching_record(
    repository,
    db,
    conversation,
):
    db.scalar.return_value = conversation

    result = repository.get_conversation(
        conversation_id=conversation.id,
        project_id=conversation.project_id,
        user_id=conversation.user_id,
    )

    assert result is conversation
    statement = db.scalar.call_args.args[0]
    assert statement is not None


def test_get_conversation_returns_none_when_not_found(
    repository,
    db,
):
    db.scalar.return_value = None

    result = repository.get_conversation(
        conversation_id=uuid4(),
        project_id=uuid4(),
        user_id=uuid4(),
    )

    assert result is None


def test_get_conversation_can_filter_by_task(
    repository,
    db,
    conversation,
):
    db.scalar.return_value = conversation

    result = repository.get_conversation(
        conversation_id=conversation.id,
        project_id=conversation.project_id,
        user_id=conversation.user_id,
        task_id=conversation.task_id,
    )

    assert result is conversation


def test_list_conversations_returns_records_and_total(
    repository,
    db,
    conversation,
):
    db.scalar.return_value = 1

    scalar_result = MagicMock()
    scalar_result.all.return_value = [conversation]
    db.scalars.return_value = scalar_result

    records, total = repository.list_conversations(
        project_id=conversation.project_id,
        task_id=conversation.task_id,
        user_id=conversation.user_id,
        offset=0,
        limit=20,
    )

    assert records == [conversation]
    assert total == 1
    db.scalar.assert_called_once()
    db.scalars.assert_called_once()


def test_list_messages_returns_ordered_records_and_total(
    repository,
    db,
):
    conversation_id = uuid4()
    messages = [
        SimpleNamespace(message_index=0),
        SimpleNamespace(message_index=1),
    ]

    db.scalar.return_value = 2

    scalar_result = MagicMock()
    scalar_result.all.return_value = messages
    db.scalars.return_value = scalar_result

    records, total = repository.list_messages(
        conversation_id=conversation_id,
        offset=0,
        limit=50,
    )

    assert records == messages
    assert total == 2

    statement = db.scalars.call_args.args[0]
    assert statement is not None


def test_create_message_pair_assigns_sequential_indexes(
    repository,
    db,
    conversation,
):
    db.scalar.side_effect = [conversation, 3]

    user_message, assistant_message = repository.create_message_pair(
        conversation_id=conversation.id,
        user_content="What is the main finding?",
        assistant_content="The main finding is supported by evidence.",
    )

    assert user_message.role == "user"
    assert assistant_message.role == "assistant"

    assert user_message.message_index == 4
    assert assistant_message.message_index == 5

    db.add_all.assert_called_once_with(
        [user_message, assistant_message]
    )
    db.commit.assert_called_once()
    assert db.refresh.call_count == 2


def test_create_first_message_pair_starts_at_zero(
    repository,
    db,
    conversation,
):
    db.scalar.side_effect = [conversation, None]

    user_message, assistant_message = repository.create_message_pair(
        conversation_id=conversation.id,
        user_content="First question",
        assistant_content="First answer",
    )

    assert user_message.message_index == 0
    assert assistant_message.message_index == 1


def test_create_message_pair_preserves_citations_and_metadata(
    repository,
    db,
    conversation,
):
    db.scalar.side_effect = [conversation, None]

    citations = [{"chunk_id": str(uuid4()), "quote": "Exact evidence"}]
    metadata = {"insufficient_evidence": False}

    user_message, assistant_message = repository.create_message_pair(
        conversation_id=conversation.id,
        user_content="Question",
        assistant_content="Answer",
        citations=citations,
        assistant_metadata=metadata,
    )

    assert user_message.citations is None
    assert assistant_message.citations == citations
    assert assistant_message.message_metadata == metadata


def test_create_message_pair_rolls_back_when_conversation_missing(
    repository,
    db,
):
    db.scalar.return_value = None

    with pytest.raises(LookupError, match="Conversation does not exist"):
        repository.create_message_pair(
            conversation_id=uuid4(),
            user_content="Question",
            assistant_content="Answer",
        )

    db.rollback.assert_called_once()
    db.add_all.assert_not_called()


def test_create_message_pair_rolls_back_on_commit_failure(
    repository,
    db,
    conversation,
):
    db.scalar.side_effect = [conversation, None]
    db.commit.side_effect = RuntimeError("Commit failed")

    with pytest.raises(RuntimeError, match="Commit failed"):
        repository.create_message_pair(
            conversation_id=conversation.id,
            user_content="Question",
            assistant_content="Answer",
        )

    db.rollback.assert_called_once()


def test_update_conversation_persists_changes(
    repository,
    db,
    conversation,
):
    result = repository.update_conversation(
        conversation,
        title="Updated title",
        status="archived",
    )

    assert result is conversation
    assert conversation.title == "Updated title"
    assert conversation.status == "archived"

    db.add.assert_called_once_with(conversation)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(conversation)


def test_update_conversation_rolls_back_on_failure(
    repository,
    db,
    conversation,
):
    db.commit.side_effect = RuntimeError("Update failed")

    with pytest.raises(RuntimeError, match="Update failed"):
        repository.update_conversation(
            conversation,
            title="Updated title",
        )

    db.rollback.assert_called_once()


def test_delete_conversation_commits(
    repository,
    db,
    conversation,
):
    repository.delete_conversation(conversation)

    db.delete.assert_called_once_with(conversation)
    db.commit.assert_called_once()


def test_delete_conversation_rolls_back_on_failure(
    repository,
    db,
    conversation,
):
    db.commit.side_effect = RuntimeError("Delete failed")

    with pytest.raises(RuntimeError, match="Delete failed"):
        repository.delete_conversation(conversation)

    db.rollback.assert_called_once()
