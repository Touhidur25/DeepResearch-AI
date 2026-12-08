
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_debate import (
    ResearchDebateCreate,
    ResearchDebateListResponse,
    ResearchDebateResponse,
)
from app.services.research_debate_service import (
    ResearchDebateNotFoundError,
    ResearchDebateService,
    ResearchDebateTaskNotCompletedError,
    ResearchResultNotFoundError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/debates",
    tags=["Research Debates"],
)


@router.post(
    "",
    response_model=ResearchDebateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_research_debate(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    debate_data: ResearchDebateCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchDebateService(db)

    try:
        return service.create_and_run_debate(
            project_id=project_id,
            task_id=task_id,
            user_id=current_user.id,
            debate_data=debate_data,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ResearchTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ResearchDebateTaskNotCompletedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ResearchResultNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "",
    response_model=ResearchDebateListResponse,
)
def get_research_debates(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchDebateService(db)

    try:
        return service.get_debates(
            project_id=project_id,
            task_id=task_id,
            user_id=current_user.id,
            offset=offset,
            limit=limit,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ResearchTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/{debate_id}",
    response_model=ResearchDebateResponse,
)
def get_research_debate(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    debate_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchDebateService(db)

    try:
        return service.get_debate(
            project_id=project_id,
            task_id=task_id,
            debate_id=debate_id,
            user_id=current_user.id,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ResearchTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ResearchDebateNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
