import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_rag import (
    ResearchRAGQuery,
    ResearchRAGResponse,
)
from app.services.research_rag_service import (
    ResearchRAGIndexNotReadyError,
    ResearchRAGService,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/rag",
    tags=["Research RAG"],
)


@router.post(
    "/query",
    response_model=ResearchRAGResponse,
    status_code=status.HTTP_200_OK,
)
def ask_about_research(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: ResearchRAGQuery,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ResearchRAGResponse:
    """Answer a question using evidence from a completed research task."""

    task_service = ResearchTaskService(db)

    try:
        task = task_service.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=current_user.id,
        )
    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found.",
        ) from exc
    except ResearchTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        ) from exc

    if task.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research RAG is available only for completed tasks.",
        )

    rag_service = ResearchRAGService(db)

    try:
        return rag_service.ask(
            task_id=str(task.id),
            question=payload.question,
            top_k=payload.top_k,
            topic=task.topic,
            output_language=task.output_language,
        )
    except ResearchRAGIndexNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research index is not ready yet. Please try again later.",
        ) from exc