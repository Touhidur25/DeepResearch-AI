
import logging
import uuid
from typing import Any

from fastapi.encoders import jsonable_encoder

from app.db.session import SessionLocal
from app.graphs.research_graph import research_graph
from app.models.research_task import ResearchTask
from app.repositories.research_result_repository import (
    ResearchResultRepository,
)
from app.services.knowledge_graph_persistence_service import (
    KnowledgeGraphPersistenceService,
)
from app.services.research_task_worker_service import (
    ResearchTaskWorkerService,
)
from app.workers.celery_app import celery_app
from app.workers.research_indexing_tasks import (
    index_research_result_task,
)


logger = logging.getLogger(__name__)


def _build_progress_message(state: dict[str, Any]) -> str:
    """
    Build a readable progress message from the current graph stage.
    """

    stage = state.get("current_stage")

    if not isinstance(stage, str) or not stage.strip():
        return "Research is being processed."

    stage_messages = {
        "initialized": "Research task initialized.",
        "planning_completed": "Research plan generated.",
        "search_completed": "Web source search completed.",
        "extraction_completed": "Source extraction completed.",
        "source_assessment_completed": "Source assessment completed.",
        "cross_source_analysis_completed": (
            "Cross-source analysis completed."
        ),
        "fact_verification_completed": "Fact verification completed.",
        "research_gap_detection_completed": (
            "Research gap detection completed."
        ),
        "pros_cons_analysis_completed": (
            "Pros and cons analysis completed."
        ),
        "comparison_analysis_completed": (
            "Research comparison completed."
        ),
        "timeline_generation_completed": (
            "Research timeline generated."
        ),
        "evidence_confidence_analysis_completed": (
            "Evidence and confidence analysis completed."
        ),
        "knowledge_graph_extraction_completed": (
            "Knowledge graph extraction completed."
        ),
        "gap_recommendations_completed": (
            "Research gap recommendations completed."
        ),
    }

    return stage_messages.get(
        stage,
        stage.replace("_", " ").capitalize() + ".",
    )


def _dispatch_research_indexing(
    task_id: uuid.UUID,
) -> dict[str, Any]:
    """
    Dispatch RAG indexing independently from research completion.

    Dispatch failure must never change an already-completed
    research task into a failed task.
    """

    try:
        async_result = index_research_result_task.delay(
            str(task_id)
        )

        return {
            "status": "queued",
            "celery_task_id": getattr(
                async_result,
                "id",
                None,
            ),
        }

    except Exception:
        logger.exception(
            "Failed to dispatch RAG indexing for research task %s.",
            task_id,
        )

        return {
            "status": "dispatch_failed",
            "message": (
                "Research completed successfully, but RAG indexing "
                "could not be queued."
            ),
        }


@celery_app.task(
    bind=True,
    name="workers.execute_research_task",
    max_retries=0,
)
def execute_research_task(self, task_id: str) -> dict:
    """
    Execute a research task through the LangGraph pipeline.

    The worker:
    1. Starts the queued task.
    2. Executes the research graph.
    3. Streams progress updates into task events.
    4. Checks cancellation between graph nodes.
    5. Persists the complete research result.
    6. Persists the knowledge graph.
    7. Marks the task completed atomically with persistence.
    8. Dispatches independent RAG indexing after completion.
    """

    parsed_task_id = uuid.UUID(task_id)
    db = SessionLocal()

    service = ResearchTaskWorkerService(db)

    worker_task_id = getattr(self.request, "id", None)

    try:
        started = service.start_task(parsed_task_id)

        if not started:
            return {
                "task_id": task_id,
                "status": "skipped",
                "message": (
                    "Task is no longer queued or is unavailable."
                ),
            }

        task = db.get(ResearchTask, parsed_task_id)

        if task is None:
            raise RuntimeError(
                "Research task could not be loaded after starting."
            )

        # Copy task inputs before graph execution.
        initial_state = {
            "task_id": str(task.id),
            "topic": task.topic,
            "depth": task.depth,
            "mode": task.mode,
            "output_language": task.output_language,
            "max_sources": task.max_sources,
            "additional_instructions": (
                task.additional_instructions
            ),
        }

        final_state: dict[str, Any] | None = None

        # LangGraph values mode emits the cumulative state
        # after each completed node.
        for state in research_graph.stream(
            initial_state,
            stream_mode="values",
        ):
            if not isinstance(state, dict):
                continue

            final_state = state

            if service.is_cancelled(parsed_task_id):
                return {
                    "task_id": task_id,
                    "status": "cancelled",
                    "message": "Research task was cancelled.",
                }

            graph_progress = state.get("progress", 0)

            if (
                isinstance(graph_progress, int)
                and not isinstance(graph_progress, bool)
            ):
                # Keep 100% reserved for successful persistence.
                progress = min(max(graph_progress, 0), 99)

                if progress > 0:
                    updated = service.update_progress(
                        task_id=parsed_task_id,
                        progress=progress,
                        message=_build_progress_message(state),
                        event_data={
                            "worker_task_id": worker_task_id,
                            "current_stage": state.get("current_stage"),
                            "graph_progress": graph_progress,
                        },
                    )

                    if not updated:
                        if service.is_cancelled(parsed_task_id):
                            return {
                                "task_id": task_id,
                                "status": "cancelled",
                                "message": "Research task was cancelled.",
                            }

                        raise RuntimeError(
                            "Research task stopped accepting progress updates."
                        )

        if final_state is None:
            raise RuntimeError(
                "Research graph did not produce a final state."
            )

        if service.is_cancelled(parsed_task_id):
            return {
                "task_id": task_id,
                "status": "cancelled",
                "message": "Research task was cancelled.",
            }

        # Convert UUIDs, datetimes and other supported values
        # into JSON-compatible data for PostgreSQL JSONB.
        result_payload = jsonable_encoder(final_state)

        if not isinstance(result_payload, dict):
            raise TypeError(
                "Research graph result must be a dictionary."
            )

        result_repository = ResearchResultRepository(db)

        knowledge_graph_service = KnowledgeGraphPersistenceService(db)

        # Save the complete research output without committing.
        result_repository.create_or_update(
            task_id=parsed_task_id,
            result=result_payload,
        )

        # Persist entities, relationships and evidence in the
        # same transaction as the research result.
        knowledge_graph_counts = knowledge_graph_service.persist(
            task_id=parsed_task_id,
            knowledge_entities=final_state.get(
                "knowledge_entities",
                [],
            ),
            knowledge_relationships=final_state.get(
                "knowledge_relationships",
                [],
            ),
            source_summaries=final_state.get(
                "source_summaries",
                [],
            ),
            commit=False,
        )

        # complete_task commits the research result, knowledge graph,
        # task status and completion event in one transaction.
        completed = service.complete_task(
            task_id=parsed_task_id,
            message=(
                "Research completed and results were saved successfully."
            ),
        )

        if not completed:
            if service.is_cancelled(parsed_task_id):
                return {
                    "task_id": task_id,
                    "status": "cancelled",
                    "message": (
                        "Research task was cancelled before completion."
                    ),
                }

            return {
                "task_id": task_id,
                "status": "skipped",
                "message": (
                    "Task was no longer running when completion was attempted."
                ),
            }

        # The research task is already committed as completed.
        # RAG indexing runs independently and cannot fail the
        # completed research task.
        indexing_dispatch = _dispatch_research_indexing(
            parsed_task_id
        )

        return {
            "task_id": task_id,
            "status": "completed",
            "message": "Research completed successfully.",
            "knowledge_graph": knowledge_graph_counts,
            "rag_indexing": indexing_dispatch,
        }

    except Exception:
        # Ensure any pending result/graph writes are discarded
        # before recording the task failure.
        db.rollback()

        failed = service.fail_task(
            task_id=parsed_task_id,
            message="Research execution failed.",
            event_data={
                "error_type": "research_execution_failed",
                "worker_task_id": worker_task_id,
            },
        )

        if not failed and service.is_cancelled(parsed_task_id):
            return {
                "task_id": task_id,
                "status": "cancelled",
                "message": "Research task was cancelled.",
            }

        raise

    finally:
        db.close()
