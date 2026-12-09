
import uuid

from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models.research_memory import ResearchMemory
from app.models.research_project import ResearchProject
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.models.user import User
from app.repositories.research_memory_repository import (
    ResearchMemoryRepository,
)
from app.services.research_embedding_service import (
    ResearchEmbeddingService,
)
from app.workers.research_memory_tasks import (
    index_research_memory_task,
)


def main():
    user_id = uuid.uuid4()
    other_user_id = uuid.uuid4()

    project_id = uuid.uuid4()
    other_project_id = uuid.uuid4()

    task_id = uuid.uuid4()
    other_task_id = uuid.uuid4()

    email = f"memory-e2e-{user_id}@example.test"
    other_email = f"memory-e2e-{other_user_id}@example.test"

    db = SessionLocal()
    async_result = None
    second_async_result = None

    try:
        # --------------------------------------------------
        # 1. Create temporary records in foreign-key order
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=email,
            full_name="Memory Integration Test",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        other_user = User(
            id=other_user_id,
            email=other_email,
            full_name="Memory Isolation Test",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add_all([user, other_user])
        db.flush()

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Temporary Memory Integration Project",
            description="Temporary project-scoped memory verification.",
            status="active",
        )

        other_project = ResearchProject(
            id=other_project_id,
            user_id=other_user_id,
            title="Temporary Memory Isolation Project",
            description="Temporary cross-project isolation verification.",
            status="active",
        )

        db.add_all([project, other_project])
        db.flush()

        task = ResearchTask(
            id=task_id,
            project_id=project_id,
            topic=(
                "Artificial intelligence and medical image "
                "analysis in healthcare"
            ),
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )

        other_task = ResearchTask(
            id=other_task_id,
            project_id=other_project_id,
            topic="Renewable energy storage technologies",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )

        db.add_all([task, other_task])
        db.flush()

        source_content = (
            "Artificial intelligence can support medical image "
            "analysis by identifying patterns in medical scans. "
            "Machine learning models can assist clinicians in "
            "detecting abnormalities and classifying medical "
            "images. Clinical validation and expert review remain "
            "important for safe medical decision making."
        )

        research_result = ResearchResult(
            task_id=task_id,
            result={
                "source_summaries": [
                    {
                        "source_id": "memory-e2e-source-1",
                        "title": "AI Medical Imaging Test Source",
                        "url": "https://example.test/medical-imaging",
                        "source_category": "academic",
                        "credibility_score": 0.95,
                        "extracted_content": source_content,
                    }
                ],
                "verified_findings": [
                    {
                        "finding": (
                            "Artificial intelligence can assist "
                            "medical image analysis."
                        ),
                        "explanation": (
                            "Machine learning models identify "
                            "patterns in medical scans and assist "
                            "with image classification."
                        ),
                        "verification_status": "verified",
                        "verified_source_ids": [
                            "memory-e2e-source-1"
                        ],
                        "verification_confidence": 0.95,
                        "evidence": [
                            {
                                "source_id": "memory-e2e-source-1",
                                "quote": (
                                    "Artificial intelligence can "
                                    "support medical image analysis "
                                    "by identifying patterns in "
                                    "medical scans."
                                ),
                            }
                        ],
                    }
                ],
                "unanswered_questions": [
                    (
                        "How can clinical validation improve "
                        "medical AI reliability?"
                    )
                ],
                "overall_conclusion": (
                    "Artificial intelligence can assist medical "
                    "image analysis when supported by clinical "
                    "validation and expert review."
                ),
            },
        )

        other_result = ResearchResult(
            task_id=other_task_id,
            result={
                "source_summaries": [
                    {
                        "source_id": "memory-e2e-energy-source",
                        "title": "Renewable Energy Test Source",
                        "url": "https://example.test/renewable-energy",
                        "source_category": "academic",
                        "credibility_score": 0.90,
                        "extracted_content": (
                            "Battery storage systems can help "
                            "integrate renewable energy into "
                            "electricity grids."
                        ),
                    }
                ],
                "verified_findings": [
                    {
                        "finding": (
                            "Battery storage supports renewable "
                            "energy grid integration."
                        ),
                        "explanation": (
                            "Storage systems help balance "
                            "electricity supply and demand."
                        ),
                        "verification_status": "verified",
                        "verified_source_ids": [
                            "memory-e2e-energy-source"
                        ],
                        "verification_confidence": 0.90,
                        "evidence": [
                            {
                                "source_id": "memory-e2e-energy-source",
                                "quote": (
                                    "Battery storage systems can "
                                    "help integrate renewable energy "
                                    "into electricity grids."
                                ),
                            }
                        ],
                    }
                ],
            },
        )

        db.add_all([research_result, other_result])
        db.commit()

        print("PASS: Temporary users created")
        print("PASS: Separate projects created")
        print("PASS: Completed research tasks and results created")

        # --------------------------------------------------
        # 2. Dispatch memory indexing through Redis
        # --------------------------------------------------

        print("\nDispatching memory indexing through Redis...")

        async_result = index_research_memory_task.delay(
            str(task_id)
        )

        print("Celery task ID:", async_result.id)
        print("Waiting for the Celery worker...")

        worker_result = async_result.get(
            timeout=240,
            propagate=True,
        )

        assert worker_result["status"] == "completed"
        assert worker_result["inserted_count"] >= 1
        assert worker_result["project_memory_count"] >= 1

        print("PASS: Memory task dispatched through Redis")
        print("PASS: Celery worker indexed research memories")
        print("Inserted memories:", worker_result["inserted_count"])

        # --------------------------------------------------
        # 3. Verify persisted memories and evidence references
        # --------------------------------------------------

        repository = ResearchMemoryRepository(db)

        project_memory_count = repository.count_by_project(
            project_id
        )

        task_memory_count = repository.count_by_task(task_id)

        assert project_memory_count >= 1
        assert task_memory_count >= 1

        stored_memories = repository.search_similar(
            project_id=project_id,
            query_embedding=ResearchEmbeddingService().embed_query(
                "How does artificial intelligence assist "
                "medical image analysis?"
            ),
            limit=10,
        )

        assert stored_memories

        verified_memories = [
            memory
            for memory in stored_memories
            if memory["memory_type"] == "finding"
        ]

        assert verified_memories

        finding_memory = verified_memories[0]

        assert (
            finding_memory["project_id"] == str(project_id)
        )

        assert finding_memory["task_id"] == str(task_id)

        assert finding_memory["confidence"] == 0.95

        assert finding_memory["source_references"]

        reference = finding_memory["source_references"][0]

        assert reference["source_id"] == "memory-e2e-source-1"

        assert reference["quote"] in source_content

        print("PASS: Memories persisted in PostgreSQL")
        print("PASS: Verified finding retrieved semantically")
        print("PASS: Original source evidence reference validated")
        print(
            "Project memory count:",
            project_memory_count,
        )

        # --------------------------------------------------
        # 4. Verify duplicate prevention
        # --------------------------------------------------

        print("\nDispatching the same memory task again...")

        second_async_result = index_research_memory_task.delay(
            str(task_id)
        )

        second_worker_result = second_async_result.get(
            timeout=240,
            propagate=True,
        )

        count_after_second_index = repository.count_by_project(
            project_id
        )

        assert (
            count_after_second_index == project_memory_count
        ), (
            "Duplicate memory records were created "
            "for the same project."
        )

        assert second_worker_result["inserted_count"] == 0

        print("PASS: Repeated indexing created no duplicate memories")

        # --------------------------------------------------
        # 5. Verify project isolation
        # --------------------------------------------------

        other_async_result = index_research_memory_task.delay(
            str(other_task_id)
        )

        other_worker_result = other_async_result.get(
            timeout=240,
            propagate=True,
        )

        assert other_worker_result["inserted_count"] >= 1

        other_project_memories = repository.count_by_project(
            other_project_id
        )

        assert other_project_memories >= 1

        original_project_results = repository.search_similar(
            project_id=project_id,
            query_embedding=ResearchEmbeddingService().embed_query(
                "Battery storage systems and renewable energy grids"
            ),
            limit=20,
        )

        assert all(
            memory["project_id"] == str(project_id)
            for memory in original_project_results
        )

        assert all(
            memory["task_id"] != str(other_task_id)
            for memory in original_project_results
        )

        other_project_results = repository.search_similar(
            project_id=other_project_id,
            query_embedding=ResearchEmbeddingService().embed_query(
                "Battery storage systems and renewable energy grids"
            ),
            limit=20,
        )

        assert other_project_results

        assert all(
            memory["project_id"] == str(other_project_id)
            for memory in other_project_results
        )

        print("PASS: Separate project memories indexed")
        print("PASS: Cross-project memory isolation verified")

        print("\nALL ASYNCHRONOUS RESEARCH MEMORY E2E CHECKS PASSED")

    finally:
        pending_results = [
            result
            for result in (async_result, second_async_result)
            if result is not None
        ]

        # Never remove records while a worker is processing them.
        if any(not result.ready() for result in pending_results):
            print(
                "\nWARNING: A Celery task is still running. "
                "Temporary database records were not deleted."
            )
            db.close()
            return

        db.rollback()

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchMemory).where(
                    ResearchMemory.project_id.in_(
                        [project_id, other_project_id]
                    )
                )
            )

            cleanup_db.execute(
                delete(ResearchResult).where(
                    ResearchResult.task_id.in_(
                        [task_id, other_task_id]
                    )
                )
            )

            cleanup_db.execute(
                delete(ResearchTask).where(
                    ResearchTask.id.in_(
                        [task_id, other_task_id]
                    )
                )
            )

            cleanup_db.execute(
                delete(ResearchProject).where(
                    ResearchProject.id.in_(
                        [project_id, other_project_id]
                    )
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id.in_([user_id, other_user_id])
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
