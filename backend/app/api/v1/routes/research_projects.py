
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_project import (
    ResearchProjectCreate,
    ResearchProjectResponse,
    ResearchProjectUpdate,
)
from app.services.research_project_service import (
    ResearchProjectNotFoundError,
    ResearchProjectService,
)


router = APIRouter(
    prefix="/research-projects",
    tags=["Research Projects"],
)


@router.post(
    "",
    response_model=ResearchProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_research_project(
    project_data: ResearchProjectCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchProjectService(db)

    return service.create_project(
        user_id=current_user.id,
        project_data=project_data,
    )


@router.get(
    "",
    response_model=list[ResearchProjectResponse],
)
def get_research_projects(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchProjectService(db)

    return service.get_projects(
        user_id=current_user.id,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/{project_id}",
    response_model=ResearchProjectResponse,
)
def get_research_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchProjectService(db)

    try:
        return service.get_project(
            project_id=project_id,
            user_id=current_user.id,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{project_id}",
    response_model=ResearchProjectResponse,
)
def update_research_project(
    project_id: uuid.UUID,
    project_data: ResearchProjectUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchProjectService(db)

    try:
        return service.update_project(
            project_id=project_id,
            user_id=current_user.id,
            project_data=project_data,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_research_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchProjectService(db)

    try:
        service.delete_project(
            project_id=project_id,
            user_id=current_user.id,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
