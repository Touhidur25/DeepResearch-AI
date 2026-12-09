
import uuid

from celery.result import AsyncResult
from fastapi import HTTPException
from langchain_core.runnables import RunnableLambda
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models.research_chunk import ResearchChunk
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.models.user import User
from app.repositories.research_chunk_repository import (
    ResearchChunkRepository,
)
from app.schemas.research_rag import ResearchRAGQuery
from app.services.research_embedding_service import (
    ResearchEmbeddingService,
)
from app.services.research_rag_service import ResearchRAGService
from app.api.v1.routes.research_rag import ask_about_research
from app.workers.research_indexing_tasks import (
    index_research_result_task,
)


def main():
    user_id = uuid.uuid4()
    other_user_id = uuid.uuid4()
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()

    email = f"rag-e2e-{user_id}@example.test"

    db = SessionLocal()
    async_result = None
    original_get_llm = ResearchRAGService._get_llm

    try:
        # --------------------------------------------------
        # 1. Create temporary records in foreign-key order
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=email,
            full_name="RAG Integration Test",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add(user)
        db.flush()

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Temporary RAG Integration Project",
            description="Temporary asynchronous RAG verification.",
            status="active",
        )

        db.add(project)
        db.flush()

        task = ResearchTask(
            id=task_id,
            project_id=project_id,
            topic=(
                "Artificial intelligence in healthcare "
                "and medical image analysis"
            ),
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )

        db.add(task)
        db.flush()

        source_content = (
            "Artificial intelligence in healthcare can support "
            "medical image analysis by identifying patterns in "
            "medical scans and helping clinicians interpret "
            "complex imaging data. Machine learning models can "
            "assist with detecting abnormalities, classifying "
            "medical images, and supporting clinical decision "
            "making. These systems can improve research workflows "
            "when their predictions are evaluated using reliable "
            "clinical evidence and expert review."
        )

        research_result = ResearchResult(
            task_id=task_id,
            result={
                "source_summaries": [
                    {
                        "source_id": "rag-e2e-source-1",
                        "title": "AI in Healthcare - Test Source",
                        "url": "https://example.test/ai-healthcare",
                        "source_category": "academic",
                        "credibility_score": 0.95,
                        "extracted_content": source_content,
                    }
                ],
                "verified_findings": [],
            },
        )

        db.add(research_result)
        db.commit()

        print("PASS: Temporary user created")
        print("PASS: Temporary project created")
        print("PASS: Temporary completed task and result created")

        # --------------------------------------------------
        # 2. Dispatch indexing through the Redis broker
        # --------------------------------------------------

        print("\nDispatching indexing task through Redis...")

        async_result = index_research_result_task.delay(
            str(task_id)
        )

        print(
            "Celery task ID:",
            async_result.id,
        )

        print("Waiting for the Celery worker...")

        worker_result = async_result.get(
            timeout=240,
            propagate=True,
        )

        assert worker_result["status"] == "completed"
        assert worker_result["chunk_count"] >= 1

        print("PASS: Task dispatched through Redis")
        print("PASS: Celery worker executed indexing asynchronously")
        print(
            "Indexed chunks:",
            worker_result["chunk_count"],
        )

        # --------------------------------------------------
        # 3. Verify persisted chunks and vector retrieval
        # --------------------------------------------------

        embedding_service = ResearchEmbeddingService()

        question = (
            "How can artificial intelligence support "
            "medical image analysis in healthcare?"
        )

        query_embedding = embedding_service.embed_query(
            question
        )

        repository = ResearchChunkRepository(db)

        indexed_chunks = repository.search_similar(
            task_id=task_id,
            query_embedding=query_embedding,
            limit=8,
        )

        assert indexed_chunks, (
            "No chunks returned from PostgreSQL vector search."
        )

        candidate = indexed_chunks[0]

        assert candidate["similarity"] >= 0.25, (
            "The relevant source did not pass the retrieval "
            "similarity threshold."
        )

        assert candidate["source_id"] == "rag-e2e-source-1"

        print("PASS: PostgreSQL chunks retrieved")
        print(
            "PASS: Semantic retrieval similarity:",
            round(candidate["similarity"], 4),
        )

        # --------------------------------------------------
        # 4. Mock only the Groq answer generation
        # --------------------------------------------------

        quote = candidate["content"][:200].strip()

        assert len(quote) >= 10

        fake_model_response = {
            "answer": (
                "Artificial intelligence can support medical "
                "image analysis by identifying patterns in scans, "
                "classifying images, and assisting clinicians."
            ),
            "sufficient_evidence": True,
            "citations": [
                {
                    "chunk_id": str(candidate["id"]),
                    "quote": quote,
                }
            ],
            "limitations": [
                "Clinical decisions still require expert review."
            ],
        }

        class FakeLLM:
            def with_structured_output(
                self,
                schema,
                method=None,
            ):
                return RunnableLambda(
                    lambda _: fake_model_response
                )

        ResearchRAGService._get_llm = staticmethod(
            lambda: FakeLLM()
        )

        # --------------------------------------------------
        # 5. Verify ownership protection
        # --------------------------------------------------

        unauthorized_user = User(
            id=other_user_id,
            email=f"unauthorized-{other_user_id}@example.test",
            full_name="Unauthorized Test User",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        try:
            ask_about_research(
                project_id=project_id,
                task_id=task_id,
                payload=ResearchRAGQuery(
                    question=question
                ),
                current_user=unauthorized_user,
                db=db,
            )

            raise AssertionError(
                "Unauthorized user was unexpectedly allowed."
            )

        except HTTPException as exc:
            assert exc.status_code == 404

        print("PASS: Unauthorized task access rejected")

        # --------------------------------------------------
        # 6. Verify the actual RAG API route
        # --------------------------------------------------

        response = ask_about_research(
            project_id=project_id,
            task_id=task_id,
            payload=ResearchRAGQuery(
                question=question
            ),
            current_user=user,
            db=db,
        )

        assert response.sufficient_evidence is True
        assert response.answer
        assert response.retrieved_chunk_count >= 1
        assert len(response.citations) >= 1

        citation = response.citations[0]

        assert citation.chunk_id == str(candidate["id"])
        assert citation.source_id == "rag-e2e-source-1"
        assert citation.quote in candidate["content"]

        print("PASS: Authorized RAG API request")
        print("PASS: Evidence-grounded answer returned")
        print("PASS: Citation validated against indexed content")
        print(
            "RAG answer:",
            response.answer,
        )

        print("\nALL ASYNCHRONOUS RAG E2E CHECKS PASSED")

    finally:
        ResearchRAGService._get_llm = staticmethod(
            original_get_llm
        )

        # Do not delete parent records while a worker might
        # still be processing this task.
        if (
            async_result is not None
            and not async_result.ready()
        ):
            print(
                "\nWARNING: Celery task is still running. "
                "Temporary database records were not deleted "
                "to avoid interfering with the worker."
            )

            db.close()
            return

        # --------------------------------------------------
        # 7. Remove only this test's temporary database data
        # --------------------------------------------------

        db.rollback()

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchChunk).where(
                    ResearchChunk.task_id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchResult).where(
                    ResearchResult.task_id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchTask).where(
                    ResearchTask.id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchProject).where(
                    ResearchProject.id == project_id
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id == user_id
                )
            )

            cleanup_db.commit()

            print("\nPASS: Temporary test data cleaned up")

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()
            db.close()


if __name__ == "__main__":
    main()
