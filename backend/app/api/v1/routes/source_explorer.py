
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.source_explorer import (
    SourceExplorerContentResponse,
    SourceExplorerDetail,
    SourceExplorerFindingsResponse,
    SourceExplorerListResponse,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)
from app.services.source_explorer_service import (
    SourceExplorerService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/sources",
    tags=["Source Explorer"],
)


def _verify_completed_task(
    db: Session,
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User,
):
    try:
        task = ResearchTaskService(db).get_task(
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
            detail=(
                "Source Explorer is available only "
                "for completed research tasks."
            ),
        )

    return task


def _handle_service_error(exc: Exception):
    if isinstance(exc, LookupError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ValueError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    raise exc


@router.get(
    "",
    response_model=SourceExplorerListResponse,
)
def list_sources(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    query: str | None = Query(default=None, max_length=300),
    category: str | None = Query(default=None, max_length=100),
    publisher_type: str | None = Query(default=None, max_length=100),
    min_credibility: float | None = Query(
        default=None,
        ge=0,
        le=1,
    ),
    min_relevance: float | None = Query(
        default=None,
        ge=0,
        le=1,
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    _verify_completed_task(
        db,
        project_id,
        task_id,
        current_user,
    )

    try:
        return SourceExplorerService(db).list_sources(
            task_id=task_id,
            query=query,
            category=category,
            publisher_type=publisher_type,
            min_credibility=min_credibility,
            min_relevance=min_relevance,
            offset=offset,
            limit=limit,
        )
    except (LookupError, ValueError) as exc:
        _handle_service_error(exc)


@router.get(
    "/{source_id}/findings",
    response_model=SourceExplorerFindingsResponse,
)
def get_source_findings(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    source_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    _verify_completed_task(
        db,
        project_id,
        task_id,
        current_user,
    )

    try:
        return SourceExplorerService(db).get_source_findings(
            task_id=task_id,
            source_id=source_id,
        )
    except (LookupError, ValueError) as exc:
        _handle_service_error(exc)


@router.get(
    "/{source_id}/content",
    response_model=SourceExplorerContentResponse,
)
def get_source_content(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    source_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    _verify_completed_task(
        db,
        project_id,
        task_id,
        current_user,
    )

    try:
        return SourceExplorerService(db).get_source_content(
            task_id=task_id,
            source_id=source_id,
        )
    except (LookupError, ValueError) as exc:
        _handle_service_error(exc)


@router.get(
    "/{source_id}",
    response_model=SourceExplorerDetail,
)
def get_source(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    source_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    _verify_completed_task(
        db,
        project_id,
        task_id,
        current_user,
    )

    try:
        return SourceExplorerService(db).get_source(
            task_id=task_id,
            source_id=source_id,
        )
    except (LookupError, ValueError) as exc:
        _handle_service_error(exc)
