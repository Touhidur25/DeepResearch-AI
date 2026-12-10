
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_history import (
    ResearchHistoryDetail,
    ResearchHistoryListResponse,
)
from app.services.research_history_service import (
    ResearchHistoryService,
)


router = APIRouter(
    prefix="/research-history",
    tags=["Research History"],
)


@router.get(
    "",
    response_model=ResearchHistoryListResponse,
)
def get_research_history(
    query: str | None = Query(default=None, max_length=500),
    task_status: Literal[
        "pending",
        "queued",
        "running",
        "completed",
        "failed",
        "cancelled",
    ] | None = Query(default=None, alias="status"),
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
    service = ResearchHistoryService(db)

    try:
        return service.list_history(
            user_id=current_user.id,
            query=query,
            status=task_status,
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
    response_model=ResearchHistoryDetail,
)
def get_research_history_detail(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchHistoryService(db)

    try:
        return service.get_history_detail(
            task_id=task_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
