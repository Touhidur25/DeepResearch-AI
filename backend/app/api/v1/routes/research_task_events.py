
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_task_event import ResearchTaskEventResponse
from app.services.research_task_event_service import (
    ResearchProjectNotFoundError,
    ResearchTaskEventNotFoundError,
    ResearchTaskEventService,
    ResearchTaskNotFoundError,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/events",
    tags=["Research Task Events"],
)


@router.get(
    "",
    response_model=list[ResearchTaskEventResponse],
)
def get_research_task_events(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskEventService(db)

    try:
        return service.get_events(
            task_id=task_id,
            project_id=project_id,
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
    "/{event_id}",
    response_model=ResearchTaskEventResponse,
)
def get_research_task_event(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskEventService(db)

    try:
        return service.get_event(
            event_id=event_id,
            task_id=task_id,
            project_id=project_id,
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

    except ResearchTaskEventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
