
import uuid

from app.db.session import SessionLocal
from app.models.research_task import ResearchTask
from app.repositories.research_result_repository import (
    ResearchResultRepository,
)
from app.services.research_memory_indexing_service import (
    ResearchMemoryIndexingService,
)
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    name="workers.index_research_memory_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def index_research_memory_task(
    self,
    task_id: str,
) -> dict:
    """
    Extract and index reusable project-scoped research memories.

    The project ID and topic are loaded from the database instead
    of trusting values passed through the Celery message.

    This task:
    1. Loads the research task.
    2. Loads its persisted research result.
    3. Extracts reusable memories.
    4. Generates multilingual embeddings.
    5. Persists memories under the owning project.
    """

    parsed_task_id = uuid.UUID(task_id)
    db = SessionLocal()

    try:
        task = db.get(
            ResearchTask,
            parsed_task_id,
        )

        if task is None:
            raise RuntimeError(
                "Research task could not be found for memory indexing."
            )

        if task.status != "completed":
            raise RuntimeError(
                "Research task must be completed before memory indexing."
            )

        project_id = task.project_id
        task_topic = task.topic

        result_repository = ResearchResultRepository(db)

        research_result = result_repository.get_by_task(
            parsed_task_id
        )

        if research_result is None:
            raise RuntimeError(
                "Completed research result could not be found for memory indexing."
            )

        result_payload = research_result.result

        if not isinstance(result_payload, dict):
            raise TypeError(
                "Persisted research result must be a dictionary."
            )

        indexing_service = ResearchMemoryIndexingService(db)

        return indexing_service.index_research_memory(
            project_id=project_id,
            task_id=parsed_task_id,
            research_result=result_payload,
            task_topic=task_topic,
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
