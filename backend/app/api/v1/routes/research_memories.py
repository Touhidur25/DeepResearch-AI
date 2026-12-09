
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.research_project import ResearchProject
from app.schemas.research_memory import (
    ResearchMemoryItem,
    ResearchMemorySearchRequest,
    ResearchMemorySearchResponse,
)
from app.services.research_memory_retrieval_service import (
    ResearchMemoryRetrievalService,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/research-projects/{project_id}/memories",
    tags=["Research Memories"],
)


@router.post(
    "/search",
    response_model=ResearchMemorySearchResponse,
    status_code=status.HTTP_200_OK,
)
def search_project_memories(
    project_id: uuid.UUID,
    payload: ResearchMemorySearchRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_active_user),
):
    """
    Search relevant historical memories within an owned project.

    Memory retrieval is strictly scoped to the requested project.
    """
    project = (
        db.query(ResearchProject)
        .filter(
            ResearchProject.id == project_id,
            ResearchProject.user_id == current_user.id,
        )
        .first()
    )

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found.",
        )

    try:
        retrieval_service = ResearchMemoryRetrievalService(db)

        memories = retrieval_service.retrieve_project_memories(
            project_id=project_id,
            topic=payload.query,
            limit=payload.limit,
        )

        if payload.memory_type is not None:
            memories = [
                memory
                for memory in memories
                if memory.get("memory_type") == payload.memory_type
            ]

        memory_items = [
            ResearchMemoryItem(
                id=memory["memory_id"],
                task_id=memory["source_task_id"],
                memory_type=memory["memory_type"],
                content=memory["content"],
                confidence=memory["confidence"],
                similarity=memory["similarity"],
                source_references=memory["source_references"],
            )
            for memory in memories
        ]

        return ResearchMemorySearchResponse(
            project_id=project_id,
            query=payload.query,
            total=len(memory_items),
            memories=memory_items,
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Project memory search failed for project %s",
            project_id,
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Project memory search is temporarily unavailable.",
        )
