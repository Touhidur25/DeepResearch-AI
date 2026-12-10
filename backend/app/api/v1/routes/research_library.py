
import uuid
from datetime import datetime
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_library import (
    ResearchLibraryDeleteResponse,
    ResearchLibraryDetail,
    ResearchLibraryListResponse,
    ResearchLibrarySaveResponse,
)
from app.services.research_library_service import (
    ResearchLibraryService,
)


router = APIRouter(
    prefix="/research-library",
    tags=["Research Library"],
)


@router.post(
    "/{task_id}",
    response_model=ResearchLibrarySaveResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_research_to_library(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchLibraryService(db)

    try:
        return service.save_research(
            task_id=task_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get(
    "",
    response_model=ResearchLibraryListResponse,
)
def get_research_library(
    query: str | None = Query(
        default=None,
        max_length=500,
    ),
    project_id: uuid.UUID | None = None,
    mode: Literal["quick", "deep"] | None = None,
    depth: Literal[
        "beginner",
        "intermediate",
        "advanced",
        "expert",
    ] | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort_order: Literal["asc", "desc"] = "desc",
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchLibraryService(db)

    try:
        return service.list_library(
            user_id=current_user.id,
            query=query,
            project_id=project_id,
            mode=mode,
            depth=depth,
            date_from=date_from,
            date_to=date_to,
            sort_order=sort_order,
            offset=offset,
            limit=limit,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get(
    "/{task_id}",
    response_model=ResearchLibraryDetail,
)
def get_research_library_detail(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchLibraryService(db)

    try:
        return service.get_library_detail(
            task_id=task_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{task_id}",
    response_model=ResearchLibraryDeleteResponse,
)
def remove_research_from_library(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchLibraryService(db)

    try:
        return service.remove_research(
            task_id=task_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
