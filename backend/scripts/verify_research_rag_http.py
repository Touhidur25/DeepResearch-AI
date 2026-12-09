
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import delete

import app.api.v1.routes.research_rag as route_module
from app.core.config import settings
from app.db.session import SessionLocal, get_db
from app.main import app
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.models.user import User
from app.schemas.research_rag import (
    ResearchRAGCitation,
    ResearchRAGResponse,
)
from app.services.research_rag_service import (
    ResearchRAGIndexNotReadyError,
)


def create_token(user_id: uuid.UUID) -> str:
    """Create a short-lived JWT for HTTP integration testing."""

    return jwt.encode(
        {
            "sub": str(user_id),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def main() -> None:
    user_id = uuid.uuid4()
    other_user_id = uuid.uuid4()
    project_id = uuid.uuid4()

    completed_task_id = uuid.uuid4()
    running_task_id = uuid.uuid4()
    unindexed_task_id = uuid.uuid4()

    task_ids = [
        completed_task_id,
        running_task_id,
        unindexed_task_id,
    ]

    db = SessionLocal()

    original_rag_service = route_module.ResearchRAGService
    original_db_override = app.dependency_overrides.get(get_db)

    try:
        # --------------------------------------------------
        # 1. Create temporary users
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=f"rag-http-{user_id}@example.test",
            full_name="RAG HTTP Integration User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add(user)
        db.flush()

        other_user = User(
            id=other_user_id,
            email=f"rag-http-other-{other_user_id}@example.test",
            full_name="RAG HTTP Unauthorized User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add(other_user)
        db.flush()

        print("PASS: Temporary users created")

        # --------------------------------------------------
        # 2. Create project
        # --------------------------------------------------

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Temporary RAG HTTP Project",
            description="HTTP integration verification.",
            status="active",
        )

        db.add(project)
        db.flush()

        print("PASS: Temporary project created")

        # --------------------------------------------------
        # 3. Create research tasks
        # --------------------------------------------------

        completed_task = ResearchTask(
            id=completed_task_id,
            project_id=project_id,
            topic="Artificial Intelligence Research",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )

        running_task = ResearchTask(
            id=running_task_id,
            project_id=project_id,
            topic="Running Research Task",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="running",
            progress=50,
        )

        unindexed_task = ResearchTask(
            id=unindexed_task_id,
            project_id=project_id,
            topic="Research Without RAG Index",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )

        db.add_all(
            [
                completed_task,
                running_task,
                unindexed_task,
            ]
        )

        # Important: Insert the tasks before ResearchResult.
        db.flush()

        print("PASS: Temporary research tasks created")

        # --------------------------------------------------
        # 4. Create completed research result
        # --------------------------------------------------

        research_result = ResearchResult(
            task_id=completed_task_id,
            result={
                "source_summaries": [],
                "verified_findings": [],
            },
        )

        db.add(research_result)
        db.commit()

        print("PASS: Temporary research result created")

        # --------------------------------------------------
        # 5. Prepare fake RAG response
        # --------------------------------------------------

        citation = ResearchRAGCitation(
            chunk_id=str(uuid.uuid4()),
            source_id="http-test-source-1",
            title="HTTP Test Research Source",
            url="https://example.test/http-rag",
            quote=(
                "Artificial intelligence can help researchers "
                "analyze complex information."
            ),
            similarity=0.91,
        )

        fake_response = ResearchRAGResponse(
            task_id=str(completed_task_id),
            question="How can AI help researchers?",
            answer=(
                "Artificial intelligence can help researchers "
                "analyze complex information."
            ),
            sufficient_evidence=True,
            citations=[citation],
            limitations=[
                "This is an HTTP integration test."
            ],
            retrieved_chunk_count=1,
        )

        class FakeResearchRAGService:
            def __init__(self, session):
                self.session = session

            def ask(self, **kwargs):
                if kwargs["task_id"] == str(unindexed_task_id):
                    raise ResearchRAGIndexNotReadyError(
                        "Research index is not ready."
                    )

                return fake_response

        route_module.ResearchRAGService = FakeResearchRAGService

        # --------------------------------------------------
        # 6. Override database dependency
        # --------------------------------------------------

        def override_get_db():
            request_db = SessionLocal()

            try:
                yield request_db
            finally:
                request_db.close()

        app.dependency_overrides[get_db] = override_get_db

        # --------------------------------------------------
        # 7. Prepare HTTP client and authentication
        # --------------------------------------------------

        endpoint = (
            f"/api/v1/research-projects/{project_id}"
            f"/tasks/{completed_task_id}/rag/query"
        )

        payload = {
            "question": "How can AI help researchers?",
            "top_k": 8,
        }

        user_headers = {
            "Authorization": f"Bearer {create_token(user_id)}"
        }

        other_user_headers = {
            "Authorization": f"Bearer {create_token(other_user_id)}"
        }

        with TestClient(app) as client:

            # ----------------------------------------------
            # 8. Successful authenticated HTTP request
            # ----------------------------------------------

            response = client.post(
                endpoint,
                json=payload,
                headers=user_headers,
            )

            assert response.status_code == 200, response.text

            response_data = response.json()

            assert response_data["task_id"] == str(
                completed_task_id
            )
            assert response_data["sufficient_evidence"] is True
            assert response_data["answer"]
            assert response_data["retrieved_chunk_count"] == 1
            assert len(response_data["citations"]) == 1

            returned_citation = response_data["citations"][0]

            assert returned_citation["chunk_id"] == citation.chunk_id
            assert returned_citation["source_id"] == citation.source_id
            assert returned_citation["quote"] == citation.quote

            print("PASS: Authenticated HTTP request returned 200")
            print("PASS: RAG response schema serialized correctly")
            print("PASS: Citation fields serialized correctly")

            # ----------------------------------------------
            # 9. Missing authentication
            # ----------------------------------------------

            missing_token_response = client.post(
                endpoint,
                json=payload,
            )

            assert missing_token_response.status_code == 401

            print("PASS: Missing JWT rejected with 401")

            # ----------------------------------------------
            # 10. Invalid authentication
            # ----------------------------------------------

            invalid_token_response = client.post(
                endpoint,
                json=payload,
                headers={
                    "Authorization": "Bearer invalid.jwt.token"
                },
            )

            assert invalid_token_response.status_code == 401

            print("PASS: Invalid JWT rejected with 401")

            # ----------------------------------------------
            # 11. Unauthorized project access
            # ----------------------------------------------

            unauthorized_response = client.post(
                endpoint,
                json=payload,
                headers=other_user_headers,
            )

            assert unauthorized_response.status_code == 404

            print(
                "PASS: Unauthorized project access rejected with 404"
            )

            # ----------------------------------------------
            # 12. Incomplete task rejection
            # ----------------------------------------------

            running_endpoint = (
                f"/api/v1/research-projects/{project_id}"
                f"/tasks/{running_task_id}/rag/query"
            )

            running_response = client.post(
                running_endpoint,
                json=payload,
                headers=user_headers,
            )

            assert running_response.status_code == 409

            print("PASS: Incomplete task rejected with 409")

            # ----------------------------------------------
            # 13. RAG index not ready
            # ----------------------------------------------

            unindexed_endpoint = (
                f"/api/v1/research-projects/{project_id}"
                f"/tasks/{unindexed_task_id}/rag/query"
            )

            unindexed_response = client.post(
                unindexed_endpoint,
                json=payload,
                headers=user_headers,
            )

            assert unindexed_response.status_code == 409

            print("PASS: Unavailable RAG index returned 409")

            # ----------------------------------------------
            # 14. Invalid request payload
            # ----------------------------------------------

            invalid_payload_response = client.post(
                endpoint,
                json={"question": "  "},
                headers=user_headers,
            )

            assert invalid_payload_response.status_code == 422

            print(
                "PASS: Invalid request payload rejected with 422"
            )

        print("\nALL RAG HTTP INTEGRATION CHECKS PASSED")

    finally:
        # --------------------------------------------------
        # 15. Restore application dependencies
        # --------------------------------------------------

        route_module.ResearchRAGService = original_rag_service

        if original_db_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = original_db_override

        db.rollback()
        db.close()

        # --------------------------------------------------
        # 16. Clean up only temporary test records
        # --------------------------------------------------

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchResult).where(
                    ResearchResult.task_id.in_(task_ids)
                )
            )

            cleanup_db.execute(
                delete(ResearchTask).where(
                    ResearchTask.id.in_(task_ids)
                )
            )

            cleanup_db.execute(
                delete(ResearchProject).where(
                    ResearchProject.id == project_id
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id.in_(
                        [
                            user_id,
                            other_user_id,
                        ]
                    )
                )
            )

            cleanup_db.commit()

            print(
                "\nPASS: Temporary HTTP test data cleaned up"
            )

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()


if __name__ == "__main__":
    main()
