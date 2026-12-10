
import logging
import uuid
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from app.db.session import SessionLocal
from app.graphs.research_graph import research_graph
from app.models.follow_up_research import FollowUpResearch
from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.repositories.research_result_repository import (
    ResearchResultRepository,
)
from app.services.knowledge_graph_persistence_service import (
    KnowledgeGraphPersistenceService,
)
from app.services.research_memory_retrieval_service import (
    ResearchMemoryRetrievalService,
)
from app.services.research_progress_service import (
    build_progress_event_data,
)
from app.services.research_task_worker_service import (
    ResearchTaskWorkerService,
)
from app.workers.celery_app import celery_app
from app.workers.research_indexing_tasks import (
    index_research_result_task,
)
from app.workers.research_memory_tasks import (
    index_research_memory_task,
)


logger = logging.getLogger(__name__)


def _build_progress_message(state: dict[str, Any]) -> str:
    """Build a readable progress message from the current graph stage."""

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


def _retrieve_project_memory_context(
    db,
    project_id: uuid.UUID,
    topic: str,
) -> list[dict[str, Any]]:
    """
    Retrieve previous knowledge belonging to the same project.

    Memory retrieval is optional. A retrieval failure must not prevent
    a new research task from running.
    """

    try:
        retrieval_service = ResearchMemoryRetrievalService(db)

        memories = retrieval_service.retrieve_project_memories(
            project_id=project_id,
            topic=topic,
            limit=8,
        )

        logger.info(
            "Retrieved %s project memories for research topic.",
            len(memories),
        )

        return memories

    except Exception:
        logger.exception(
            "Project memory retrieval failed for project %s. "
            "Continuing research without memory context.",
            project_id,
        )

        return []


def _compact_text(value: Any, max_length: int = 1500) -> str | None:
    """Normalize and limit a text value for follow-up context."""

    if not isinstance(value, str):
        return None

    normalized = " ".join(value.split())

    if not normalized:
        return None

    return normalized[:max_length]


def _compact_records(
    values: Any,
    allowed_fields: tuple[str, ...],
    limit: int,
) -> list[dict[str, Any]]:
    """Keep only useful fields from historical research records."""

    if not isinstance(values, list):
        return []

    records: list[dict[str, Any]] = []

    for item in values:
        if len(records) >= limit:
            break

        if isinstance(item, str):
            content = _compact_text(item)

            if content:
                records.append({"content": content})

            continue

        if not isinstance(item, dict):
            continue

        compact_record: dict[str, Any] = {}

        for field in allowed_fields:
            value = item.get(field)

            if isinstance(value, str):
                normalized = _compact_text(value)

                if normalized:
                    compact_record[field] = normalized

            elif isinstance(value, (int, float, bool)):
                compact_record[field] = value

        if compact_record:
            records.append(compact_record)

    return records


def _extract_parent_conclusions(
    result: dict[str, Any],
) -> list[str]:
    """Extract explicit conclusions from a previous research result."""

    conclusion_fields = (
        "overall_conclusion",
        "research_conclusion",
        "final_conclusion",
        "conclusion",
    )

    conclusions: list[str] = []

    for field in conclusion_fields:
        value = _compact_text(result.get(field), max_length=2000)

        if value and value not in conclusions:
            conclusions.append(value)

    additional_conclusions = result.get("conclusions")

    if isinstance(additional_conclusions, list):
        for item in additional_conclusions:
            if isinstance(item, str):
                value = _compact_text(item, max_length=2000)

            elif isinstance(item, dict):
                value = _compact_text(
                    item.get("conclusion")
                    or item.get("statement")
                    or item.get("text"),
                    max_length=2000,
                )

            else:
                value = None

            if value and value not in conclusions:
                conclusions.append(value)

            if len(conclusions) >= 10:
                break

    return conclusions[:10]


def _build_follow_up_context(
    original_task: ResearchTask,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Build a compact historical context from the parent research."""

    verified_findings = _compact_records(
        result.get("verified_findings"),
        allowed_fields=(
            "finding",
            "claim",
            "statement",
            "text",
            "summary",
            "explanation",
            "verification_status",
            "confidence",
            "verified_source_ids",
            "unsupported_source_ids",
        ),
        limit=12,
    )

    source_summaries = _compact_records(
        result.get("source_summaries"),
        allowed_fields=(
            "source_id",
            "title",
            "url",
            "summary",
            "credibility_score",
            "source_category",
        ),
        limit=12,
    )

    unanswered_questions = _compact_records(
        result.get("unanswered_questions"),
        allowed_fields=(
            "question",
            "description",
            "title",
            "reason",
            "priority",
        ),
        limit=12,
    )

    evidence_gaps = _compact_records(
        result.get("evidence_gaps"),
        allowed_fields=(
            "gap",
            "title",
            "description",
            "reason",
            "importance",
        ),
        limit=8,
    )

    methodological_gaps = _compact_records(
        result.get("methodological_gaps"),
        allowed_fields=(
            "gap",
            "title",
            "description",
            "reason",
        ),
        limit=8,
    )

    understudied_areas = _compact_records(
        result.get("understudied_areas"),
        allowed_fields=(
            "area",
            "title",
            "description",
            "reason",
        ),
        limit=8,
    )

    return {
        "original_task_id": str(original_task.id),
        "original_topic": _compact_text(
            original_task.topic,
            max_length=1000,
        ),
        "verified_findings": verified_findings,
        "conclusions": _extract_parent_conclusions(result),
        "source_summaries": source_summaries,
        "unanswered_questions": unanswered_questions,
        "evidence_gaps": evidence_gaps,
        "methodological_gaps": methodological_gaps,
        "understudied_areas": understudied_areas,
        "historical_context_only": True,
    }


def _retrieve_follow_up_context(
    db,
    follow_up_task_id: uuid.UUID,
) -> dict[str, Any] | None:
    """
    Retrieve the original research context for a follow-up task.

    Normal research tasks have no FollowUpResearch relationship and
    therefore return None without affecting their execution.
    """

    try:
        statement = select(FollowUpResearch).where(
            FollowUpResearch.follow_up_task_id == follow_up_task_id,
        )

        follow_up = db.scalar(statement)

        if follow_up is None:
            return None

        original_task = db.get(
            ResearchTask,
            follow_up.original_task_id,
        )

        if original_task is None:
            logger.warning(
                "Original research task %s was not found for "
                "follow-up task %s.",
                follow_up.original_task_id,
                follow_up_task_id,
            )
            return None

        result_statement = select(ResearchResult).where(
            ResearchResult.task_id == original_task.id,
        )

        original_result = db.scalar(result_statement)

        if original_result is None:
            logger.warning(
                "Research result for original task %s was not found.",
                original_task.id,
            )
            return None

        result_payload = original_result.result

        if not isinstance(result_payload, dict):
            logger.warning(
                "Research result for original task %s is invalid.",
                original_task.id,
            )
            return None

        context = _build_follow_up_context(
            original_task=original_task,
            result=result_payload,
        )

        logger.info(
            "Retrieved original research context for follow-up task %s "
            "from parent task %s.",
            follow_up_task_id,
            original_task.id,
        )

        return context

    except Exception:
        logger.exception(
            "Failed to retrieve original research context for "
            "follow-up task %s. Continuing without parent context.",
            follow_up_task_id,
        )

        return None


def _dispatch_research_indexing(
    task_id: uuid.UUID,
) -> dict[str, Any]:
    """Dispatch RAG indexing independently from research completion."""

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


def _dispatch_research_memory_indexing(
    task_id: uuid.UUID,
) -> dict[str, Any]:
    """Dispatch project-scoped memory indexing independently."""

    try:
        async_result = index_research_memory_task.delay(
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
            "Failed to dispatch research memory indexing "
            "for research task %s.",
            task_id,
        )

        return {
            "status": "dispatch_failed",
            "message": (
                "Research completed successfully, but project memory "
                "indexing could not be queued."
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
    2. Retrieves project memories.
    3. Retrieves original research context for follow-up tasks.
    4. Executes the research graph with available context.
    5. Streams detailed progress updates into task events.
    6. Checks cancellation between graph nodes.
    7. Persists the complete research result.
    8. Persists the knowledge graph.
    9. Marks the task completed atomically with persistence.
    10. Dispatches independent RAG indexing.
    11. Dispatches independent project memory indexing.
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

        project_id = task.project_id

        project_memory_context = _retrieve_project_memory_context(
            db=db,
            project_id=project_id,
            topic=task.topic,
        )

        follow_up_context = _retrieve_follow_up_context(
            db=db,
            follow_up_task_id=parsed_task_id,
        )

        initial_state = {
            "task_id": str(task.id),
            "project_id": str(project_id),
            "topic": task.topic,
            "depth": task.depth,
            "mode": task.mode,
            "output_language": task.output_language,
            "max_sources": task.max_sources,
            "additional_instructions": (
                task.additional_instructions
            ),
            "custom_urls": task.custom_urls or [],
            "project_memory_context": project_memory_context,
            "project_memory_count": len(
                project_memory_context
            ),
            "follow_up_context": follow_up_context or {},
            "is_follow_up": follow_up_context is not None,
        }

        final_state: dict[str, Any] | None = None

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
                progress = min(max(graph_progress, 0), 99)

                if progress > 0:
                    progress_event_data = build_progress_event_data(
                        state=state,
                        worker_task_id=worker_task_id,
                    )

                    updated = service.update_progress(
                        task_id=parsed_task_id,
                        progress=progress,
                        message=_build_progress_message(state),
                        event_data=progress_event_data,
                    )

                    if not updated:
                        if service.is_cancelled(parsed_task_id):
                            return {
                                "task_id": task_id,
                                "status": "cancelled",
                                "message": (
                                    "Research task was cancelled."
                                ),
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

        result_payload = jsonable_encoder(final_state)

        if not isinstance(result_payload, dict):
            raise TypeError(
                "Research graph result must be a dictionary."
            )

        result_repository = ResearchResultRepository(db)

        knowledge_graph_service = KnowledgeGraphPersistenceService(db)

        result_repository.create_or_update(
            task_id=parsed_task_id,
            result=result_payload,
        )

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

        rag_indexing_dispatch = _dispatch_research_indexing(
            parsed_task_id
        )

        memory_indexing_dispatch = (
            _dispatch_research_memory_indexing(
                parsed_task_id
            )
        )

        return {
            "task_id": task_id,
            "status": "completed",
            "message": "Research completed successfully.",
            "knowledge_graph": knowledge_graph_counts,
            "rag_indexing": rag_indexing_dispatch,
            "memory_indexing": memory_indexing_dispatch,
            "project_memory_count": len(project_memory_context),
            "is_follow_up": follow_up_context is not None,
        }

    except Exception:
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
