
from uuid import uuid4

from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.research_conversation import ResearchConversation
from app.models.research_conversation_message import (
    ResearchConversationMessage,
)
from app.models.research_project import ResearchProject
from app.models.research_task import ResearchTask
from app.models.user import User
from app.repositories.research_conversation_repository import (
    ResearchConversationRepository,
)


def verify_research_conversation_e2e() -> None:
    user_id = uuid4()
    project_id = uuid4()
    task_id = uuid4()

    db = SessionLocal()

    try:
        print("Creating temporary PostgreSQL test records...")

        user = User(
            id=user_id,
            email=f"conversation-e2e-{user_id}@example.test",
            full_name="Conversation Integration Test",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Temporary Conversation Integration Project",
            description="Temporary Feature 30 verification.",
            status="active",
        )
        db.add(project)
        db.flush()

        task = ResearchTask(
            id=task_id,
            project_id=project_id,
            topic="Feature 30 conversation persistence verification",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )
        db.add(task)
        db.commit()

        repository = ResearchConversationRepository(db)

        print("PASS: Temporary user, project and task created")

        conversation = repository.create_conversation(
            project_id=project_id,
            task_id=task_id,
            user_id=user_id,
            title="Conversation E2E Test",
        )

        assert conversation.id is not None
        assert conversation.status == "active"

        persisted_conversation = db.get(
            ResearchConversation,
            conversation.id,
        )

        assert persisted_conversation is not None
        assert persisted_conversation.title == "Conversation E2E Test"

        print("PASS: Conversation creation and persistence")

        first_user_message, first_assistant_message = (
            repository.create_message_pair(
                conversation_id=conversation.id,
                user_content="What is the first research question?",
                assistant_content="This is the first grounded answer.",
                citations=[
                    {
                        "chunk_id": "e2e-chunk-1",
                        "quote": "First evidence quote",
                    }
                ],
                assistant_metadata={
                    "insufficient_evidence": False,
                },
            )
        )

        second_user_message, second_assistant_message = (
            repository.create_message_pair(
                conversation_id=conversation.id,
                user_content="What is the follow-up question?",
                assistant_content="This is the second grounded answer.",
            )
        )

        assert first_user_message.message_index == 0
        assert first_assistant_message.message_index == 1
        assert second_user_message.message_index == 2
        assert second_assistant_message.message_index == 3

        assert first_user_message.role == "user"
        assert first_assistant_message.role == "assistant"
        assert second_user_message.role == "user"
        assert second_assistant_message.role == "assistant"

        assert first_assistant_message.citations == [
            {
                "chunk_id": "e2e-chunk-1",
                "quote": "First evidence quote",
            }
        ]

        print("PASS: Sequential message indexes and role persistence")
        print("PASS: Citation and assistant metadata persistence")

        messages, total = repository.list_messages(
            conversation_id=conversation.id,
            offset=0,
            limit=50,
        )

        assert total == 4
        assert [message.message_index for message in messages] == [
            0,
            1,
            2,
            3,
        ]

        print("PASS: Chronological message ordering")

        page_one, page_one_total = repository.list_messages(
            conversation_id=conversation.id,
            offset=0,
            limit=2,
        )

        page_two, page_two_total = repository.list_messages(
            conversation_id=conversation.id,
            offset=2,
            limit=2,
        )

        assert page_one_total == 4
        assert page_two_total == 4
        assert len(page_one) == 2
        assert len(page_two) == 2
        assert page_one[0].message_index == 0
        assert page_two[0].message_index == 2

        print("PASS: Message pagination")

        owned_conversation = repository.get_conversation(
            conversation_id=conversation.id,
            project_id=project_id,
            user_id=user_id,
            task_id=task_id,
        )

        assert owned_conversation is not None

        unauthorized_user_conversation = repository.get_conversation(
            conversation_id=conversation.id,
            project_id=project_id,
            user_id=uuid4(),
        )

        unauthorized_project_conversation = repository.get_conversation(
            conversation_id=conversation.id,
            project_id=uuid4(),
            user_id=user_id,
        )

        unauthorized_task_conversation = repository.get_conversation(
            conversation_id=conversation.id,
            project_id=project_id,
            user_id=user_id,
            task_id=uuid4(),
        )

        assert unauthorized_user_conversation is None
        assert unauthorized_project_conversation is None
        assert unauthorized_task_conversation is None

        print("PASS: User, project and task isolation")

        repository.delete_conversation(conversation)

        deleted_conversation = db.get(
            ResearchConversation,
            conversation.id,
        )

        remaining_messages = db.scalar(
            select(func.count(ResearchConversationMessage.id)).where(
                ResearchConversationMessage.conversation_id
                == conversation.id
            )
        )

        assert deleted_conversation is None
        assert remaining_messages == 0

        print("PASS: Conversation deletion")
        print("PASS: Message cascade deletion")

        print("\nALL RESEARCH CONVERSATION E2E CHECKS PASSED")

    finally:
        db.rollback()

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                ResearchConversationMessage.__table__.delete().where(
                    ResearchConversationMessage.conversation_id.in_(
                        select(ResearchConversation.id).where(
                            ResearchConversation.project_id == project_id
                        )
                    )
                )
            )

            cleanup_db.execute(
                ResearchConversation.__table__.delete().where(
                    ResearchConversation.project_id == project_id
                )
            )

            cleanup_db.execute(
                ResearchTask.__table__.delete().where(
                    ResearchTask.id == task_id
                )
            )

            cleanup_db.execute(
                ResearchProject.__table__.delete().where(
                    ResearchProject.id == project_id
                )
            )

            cleanup_db.execute(
                User.__table__.delete().where(
                    User.id == user_id
                )
            )

            cleanup_db.commit()
            print("PASS: Temporary test data cleanup")

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()
            db.close()


if __name__ == "__main__":
    verify_research_conversation_e2e()
