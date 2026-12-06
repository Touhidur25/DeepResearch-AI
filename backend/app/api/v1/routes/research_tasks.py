
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_task import (
    ResearchTaskCreate,
    ResearchTaskResponse,
    ResearchTaskUpdate,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks",
    tags=["Research Tasks"],
)


@router.post(
    "",
    response_model=ResearchTaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_research_task(
    project_id: uuid.UUID,
    task_data: ResearchTaskCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskService(db)

    try:
        return service.create_task(
            project_id=project_id,
            user_id=current_user.id,
            task_data=task_data,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "",
    response_model=list[ResearchTaskResponse],
)
def get_research_tasks(
    project_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskService(db)

    try:
        return service.get_tasks(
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


@router.get(
    "/{task_id}",
    response_model=ResearchTaskResponse,
)
def get_research_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskService(db)

    try:
        return service.get_task(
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


@router.patch(
    "/{task_id}",
    response_model=ResearchTaskResponse,
)
def update_research_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    task_data: ResearchTaskUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskService(db)

    try:
        return service.update_task(
            task_id=task_id,
            project_id=project_id,
            user_id=current_user.id,
            task_data=task_data,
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

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_research_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskService(db)

    try:
        service.delete_task(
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
