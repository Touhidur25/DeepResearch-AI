
import uuid

from app.db.session import SessionLocal
from app.repositories.research_result_repository import (
    ResearchResultRepository,
)
from app.services.research_indexing_service import (
    ResearchIndexingService,
)
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    name="workers.index_research_result_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def index_research_result_task(
    self,
    task_id: str,
) -> dict:
    """
    Index a completed research result for task-scoped RAG retrieval.

    This task:
    1. Loads the already-persisted research result.
    2. Generates source and verified-finding chunks.
    3. Generates multilingual embeddings.
    4. Replaces the previous task index.
    5. Persists the new vectors in PostgreSQL.
    """

    parsed_task_id = uuid.UUID(task_id)
    db = SessionLocal()

    try:
        result_repository = ResearchResultRepository(db)

        research_result = result_repository.get_by_task(
            parsed_task_id
        )

        if research_result is None:
            raise RuntimeError(
                "Completed research result could not be found."
            )

        result_payload = research_result.result

        if not isinstance(result_payload, dict):
            raise TypeError(
                "Persisted research result must be a dictionary."
            )

        indexing_service = ResearchIndexingService(db)

        return indexing_service.index_research_result(
            task_id=parsed_task_id,
            research_result=result_payload,
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
