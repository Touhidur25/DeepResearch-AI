import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.core.config import settings
from app.core.dependencies import get_current_active_user
from app.db.session import SessionLocal, get_db
from app.main import app
from app.models.research_conversation import ResearchConversation
from app.models.research_conversation_message import (
    ResearchConversationMessage,
)
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.models.user import User
from app.services import research_conversation_qa_service as qa_module


class FakeCitation:
    def model_dump(self, mode="python"):
        return {
            "chunk_id": "http-e2e-chunk-001",
            "source_id": "http-e2e-source-001",
            "title": "HTTP Integration Research Source",
            "url": "https://example.com/research-source",
            "quote": (
                "Evidence-based research improves the reliability "
                "of conclusions."
            ),
            "similarity": 0.91,
        }


class FakeResearchRAGService:
    calls = []

    def __init__(self, db):
        self.db = db

    def ask(
        self,
        *,
        task_id,
        question,
        top_k=8,
        topic,
        output_language,
    ):
        self.__class__.calls.append(
            {
                "task_id": task_id,
                "question": question,
                "top_k": top_k,
                "topic": topic,
                "output_language": output_language,
            }
        )

        return SimpleNamespace(
            task_id=str(task_id),
            question=question,
            answer=(
                "The research indicates that evidence-based "
                "analysis improves conclusion reliability."
            ),
            sufficient_evidence=True,
            citations=[FakeCitation()],
            limitations=[],
            retrieved_chunk_count=1,
        )


def create_token(user_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)

    return jwt.encode(
        {
            "sub": str(user_id),
            "exp": now + timedelta(minutes=10),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def assert_status(response, expected_status: int, label: str):
    if response.status_code != expected_status:
        raise AssertionError(
            f"{label}: expected HTTP {expected_status}, "
            f"received {response.status_code}. "
            f"Response: {response.text}"
        )

    print(f"PASS: {label} ({expected_status})")


def main():
    db = SessionLocal()

    user_id = uuid.uuid4()
    other_user_id = uuid.uuid4()
    project_id = uuid.uuid4()
    completed_task_id = uuid.uuid4()
    incomplete_task_id = uuid.uuid4()

    original_rag_service = qa_module.ResearchRAGService

    previous_db_override = app.dependency_overrides.get(get_db)
    previous_auth_override = app.dependency_overrides.get(
        get_current_active_user
    )

    conversation_id = None
    test_data_created = False

    try:
        # -----------------------------------------------------
        # 1. Create users first.
        # -----------------------------------------------------
        user = User(
            id=user_id,
            email=f"conversation-http-{user_id.hex}@example.com",
            full_name="Conversation HTTP Test User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        other_user = User(
            id=other_user_id,
            email=f"conversation-http-other-{other_user_id.hex}@example.com",
            full_name="Conversation HTTP Other User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add_all([user, other_user])
        db.flush()

        print("PASS: Temporary users persisted")

        # -----------------------------------------------------
        # 2. Create project after users.
        # -----------------------------------------------------
        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Conversation HTTP Integration Project",
            description="Temporary Feature 30 HTTP integration test.",
            status="active",
        )

        db.add(project)
        db.flush()

        print("PASS: Temporary research project persisted")

        # -----------------------------------------------------
        # 3. Create tasks using valid model constraint values.
        # -----------------------------------------------------
        completed_task = ResearchTask(
            id=completed_task_id,
            project_id=project_id,
            topic="Evidence-based research reliability",
            depth="advanced",
            mode="deep",
            output_language="english",
            max_sources=10,
            status="completed",
            progress=100,
        )

        incomplete_task = ResearchTask(
            id=incomplete_task_id,
            project_id=project_id,
            topic="Incomplete research task",
            depth="beginner",
            mode="quick",
            output_language="english",
            max_sources=5,
            status="running",
            progress=45,
        )

        db.add_all([completed_task, incomplete_task])
        db.flush()

        print("PASS: Completed and incomplete tasks persisted")

        # -----------------------------------------------------
        # 4. Create ResearchResult after completed task.
        # -----------------------------------------------------
        db.add(
            ResearchResult(
                task_id=completed_task_id,
                result={
                    "source_summaries": [],
                    "verified_findings": [],
                },
            )
        )

        db.commit()
        test_data_created = True

        print("PASS: Temporary PostgreSQL test records created")

        # -----------------------------------------------------
        # 5. Configure HTTP dependencies and mock RAG only.
        # -----------------------------------------------------
        def override_get_db():
            session = SessionLocal()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        qa_module.ResearchRAGService = FakeResearchRAGService
        FakeResearchRAGService.calls.clear()

        user_headers = {
            "Authorization": f"Bearer {create_token(user_id)}",
        }

        other_user_headers = {
            "Authorization": f"Bearer {create_token(other_user_id)}",
        }

        base_url = f"/api/v1/research-projects/{project_id}"

        task_conversations_url = (
            f"{base_url}/tasks/{completed_task_id}/conversations"
        )

        # -----------------------------------------------------
        # 6. HTTP integration checks.
        # -----------------------------------------------------
        with TestClient(app) as client:
            # Authentication.
            response = client.post(
                task_conversations_url,
                json={},
            )
            assert_status(
                response,
                401,
                "Unauthenticated conversation creation rejected",
            )

            response = client.post(
                task_conversations_url,
                headers={"Authorization": "Bearer invalid-token"},
                json={},
            )
            assert_status(response, 401, "Invalid JWT rejected")

            # Create conversation.
            response = client.post(
                task_conversations_url,
                headers=user_headers,
                json={},
            )
            assert_status(
                response,
                201,
                "Authenticated conversation creation",
            )

            created = response.json()
            conversation_id = uuid.UUID(created["id"])

            assert created["project_id"] == str(project_id)
            assert created["task_id"] == str(completed_task_id)
            assert created["user_id"] == str(user_id)
            assert created["status"] == "active"
            assert created["messages"] == []

            print("PASS: Conversation persisted and response serialized")

            conversation_url = (
                f"{base_url}/conversations/{conversation_id}"
            )
            messages_url = f"{conversation_url}/messages"

            # List conversations.
            response = client.get(
                task_conversations_url,
                headers=user_headers,
            )
            assert_status(response, 200, "Conversation listing")

            listing = response.json()

            assert listing["total"] == 1
            assert listing["conversations"][0]["id"] == str(
                conversation_id
            )

            print("PASS: Conversation list contains created conversation")

            # Invalid pagination.
            response = client.get(
                task_conversations_url,
                headers=user_headers,
                params={"offset": -1},
            )
            assert_status(
                response,
                422,
                "Invalid pagination rejected",
            )

            # First question.
            first_question = (
                "What does the research say about reliable conclusions?"
            )

            response = client.post(
                messages_url,
                headers=user_headers,
                json={"question": first_question},
            )
            assert_status(response, 200, "First research question")

            first_answer = response.json()

            assert first_answer["conversation_id"] == str(
                conversation_id
            )
            assert first_answer["answer"]
            assert first_answer["insufficient_evidence"] is False
            assert len(first_answer["citations"]) == 1
            assert first_answer["citations"][0]["chunk_id"] == (
                "http-e2e-chunk-001"
            )
            assert first_answer["user_message"]["role"] == "user"
            assert first_answer["assistant_message"]["role"] == "assistant"

            print("PASS: First question answered with citation")

            # Follow-up question.
            second_question = (
                "Can you explain why that improves reliability?"
            )

            response = client.post(
                messages_url,
                headers=user_headers,
                json={"question": second_question},
            )
            assert_status(response, 200, "Follow-up research question")

            second_answer = response.json()

            assert second_answer["answer"]
            assert len(second_answer["citations"]) == 1
            assert len(FakeResearchRAGService.calls) == 2

            contextual_question = (
                FakeResearchRAGService.calls[-1]["question"]
            )

            assert first_question in contextual_question
            assert second_question in contextual_question

            print("PASS: Follow-up question includes conversation context")

            # Retrieve conversation history.
            response = client.get(
                conversation_url,
                headers=user_headers,
            )
            assert_status(
                response,
                200,
                "Conversation detail and history retrieval",
            )

            detail = response.json()

            assert detail["id"] == str(conversation_id)
            assert len(detail["messages"]) == 4

            assert [
                message["role"] for message in detail["messages"]
            ] == [
                "user",
                "assistant",
                "user",
                "assistant",
            ]

            assert detail["messages"][0]["content"] == first_question
            assert detail["messages"][2]["content"] == second_question

            persisted_citations = detail["messages"][1]["citations"]

            assert persisted_citations
            assert (
                persisted_citations[0]["quote"]
                == "Evidence-based research improves the reliability "
                "of conclusions."
            )

            assert detail["title"] == first_question[:80]

            print(
                "PASS: Message history, order, auto-title, "
                "and citations persisted"
            )

            # Message pagination.
            response = client.get(
                conversation_url,
                headers=user_headers,
                params={"offset": 2, "limit": 2},
            )
            assert_status(
                response,
                200,
                "Conversation message pagination",
            )

            paginated_messages = response.json()["messages"]

            assert len(paginated_messages) == 2
            assert paginated_messages[0]["message_index"] == 2
            assert paginated_messages[1]["message_index"] == 3

            print("PASS: Conversation message pagination")

            # Incomplete task must reject conversation creation.
            incomplete_url = (
                f"{base_url}/tasks/{incomplete_task_id}/conversations"
            )

            response = client.post(
                incomplete_url,
                headers=user_headers,
                json={},
            )
            assert_status(
                response,
                409,
                "Incomplete research task rejected",
            )

            # Other user cannot access this project/conversation.
            response = client.post(
                task_conversations_url,
                headers=other_user_headers,
                json={},
            )
            assert_status(
                response,
                404,
                "Other user's project access rejected",
            )

            response = client.get(
                conversation_url,
                headers=other_user_headers,
            )
            assert_status(
                response,
                404,
                "Other user's conversation access rejected",
            )

            response = client.post(
                messages_url,
                headers=other_user_headers,
                json={
                    "question": "Access another user's conversation",
                },
            )
            assert_status(
                response,
                404,
                "Other user's conversation messaging rejected",
            )

            # Invalid question.
            response = client.post(
                messages_url,
                headers=user_headers,
                json={"question": " "},
            )
            assert_status(
                response,
                422,
                "Invalid message payload rejected",
            )

            # Archive conversation.
            response = client.patch(
                conversation_url,
                headers=user_headers,
                json={"status": "archived"},
            )
            assert_status(response, 200, "Conversation archive")

            assert response.json()["status"] == "archived"

            # Archived conversation cannot receive messages.
            response = client.post(
                messages_url,
                headers=user_headers,
                json={"question": "Ask after archiving"},
            )
            assert_status(
                response,
                409,
                "Archived conversation messaging rejected",
            )

            print("PASS: Archived conversation remains read-only")

            # Archived conversation remains readable.
            response = client.get(
                conversation_url,
                headers=user_headers,
            )
            assert_status(
                response,
                200,
                "Archived conversation remains readable",
            )

            assert len(response.json()["messages"]) == 4

            # Delete conversation.
            response = client.delete(
                conversation_url,
                headers=user_headers,
            )
            assert_status(
                response,
                204,
                "Conversation deletion",
            )

            response = client.get(
                conversation_url,
                headers=user_headers,
            )
            assert_status(
                response,
                404,
                "Deleted conversation cannot be retrieved",
            )

        # -----------------------------------------------------
        # 7. Verify database cascade deletion.
        # -----------------------------------------------------
        db.expire_all()

        remaining_conversations = db.scalar(
            select(func.count())
            .select_from(ResearchConversation)
            .where(ResearchConversation.id == conversation_id)
        )

        remaining_messages = db.scalar(
            select(func.count())
            .select_from(ResearchConversationMessage)
            .where(
                ResearchConversationMessage.conversation_id
                == conversation_id
            )
        )

        assert remaining_conversations == 0
        assert remaining_messages == 0

        print("PASS: Conversation and message cascade cleanup verified")

        print(
            "\nALL RESEARCH CONVERSATION HTTP INTEGRATION CHECKS PASSED"
        )

    finally:
        qa_module.ResearchRAGService = original_rag_service

        if previous_db_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_db_override

        if previous_auth_override is None:
            app.dependency_overrides.pop(
                get_current_active_user,
                None,
            )
        else:
            app.dependency_overrides[
                get_current_active_user
            ] = previous_auth_override

        try:
            db.rollback()

            if test_data_created:
                if conversation_id is not None:
                    db.execute(
                        delete(ResearchConversationMessage).where(
                            ResearchConversationMessage.conversation_id
                            == conversation_id
                        )
                    )

                    db.execute(
                        delete(ResearchConversation).where(
                            ResearchConversation.id == conversation_id
                        )
                    )

                db.execute(
                    delete(ResearchResult).where(
                        ResearchResult.task_id.in_(
                            [
                                completed_task_id,
                                incomplete_task_id,
                            ]
                        )
                    )
                )

                db.execute(
                    delete(ResearchTask).where(
                        ResearchTask.id.in_(
                            [
                                completed_task_id,
                                incomplete_task_id,
                            ]
                        )
                    )
                )

                db.execute(
                    delete(ResearchProject).where(
                        ResearchProject.id == project_id
                    )
                )

                db.execute(
                    delete(User).where(
                        User.id.in_([user_id, other_user_id])
                    )
                )

                db.commit()
                print("PASS: Temporary HTTP test data cleaned up")

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()


if __name__ == "__main__":
    main()