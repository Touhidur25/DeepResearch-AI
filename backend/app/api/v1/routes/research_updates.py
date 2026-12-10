
import uuid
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
from app.schemas.research_updates import (
    ResearchUpdateItemListResponse,
    ResearchUpdateMonitorCreate,
    ResearchUpdateMonitorDeleteResponse,
    ResearchUpdateMonitorListResponse,
    ResearchUpdateMonitorResponse,
    ResearchUpdateMonitorUpdate,
    ResearchUpdateReadResponse,
)
from app.services.research_updates_service import (
    ResearchUpdatesService,
)
from app.workers.research_update_tasks import (
    check_research_update_monitor,
)


router = APIRouter(
    prefix="/research-updates",
    tags=["Research Updates"],
)


@router.post(
    "/{library_item_id}",
    response_model=ResearchUpdateMonitorResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_research_update_monitor(
    library_item_id: uuid.UUID,
    payload: ResearchUpdateMonitorCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    try:
        return service.create_monitor(
            library_item_id=library_item_id,
            user_id=current_user.id,
            interval_hours=payload.interval_hours,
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
    response_model=ResearchUpdateMonitorListResponse,
)
def list_research_update_monitors(
    active_only: bool = False,
    sort_order: Literal["asc", "desc"] = "desc",
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    return service.list_monitors(
        user_id=current_user.id,
        active_only=active_only,
        sort_order=sort_order,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/{monitor_id}",
    response_model=ResearchUpdateMonitorResponse,
)
def get_research_update_monitor(
    monitor_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    try:
        return service.get_monitor(
            monitor_id=monitor_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{monitor_id}",
    response_model=ResearchUpdateMonitorResponse,
)
def update_research_update_monitor(
    monitor_id: uuid.UUID,
    payload: ResearchUpdateMonitorUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    try:
        return service.update_monitor(
            monitor_id=monitor_id,
            user_id=current_user.id,
            interval_hours=payload.interval_hours,
            is_active=payload.is_active,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{monitor_id}",
    response_model=ResearchUpdateMonitorDeleteResponse,
)
def delete_research_update_monitor(
    monitor_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    try:
        return service.delete_monitor(
            monitor_id=monitor_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "/{monitor_id}/check",
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_research_update_check(
    monitor_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    try:
        monitor = service.get_monitor(
            monitor_id=monitor_id,
            user_id=current_user.id,
        )

        if not monitor.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This research update monitor is paused.",
            )

        task = check_research_update_monitor.delay(
            str(monitor_id)
        )

        return {
            "message": "Research update check has been queued.",
            "monitor_id": monitor_id,
            "celery_task_id": task.id,
        }

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/{monitor_id}/items",
    response_model=ResearchUpdateItemListResponse,
)
def list_research_updates(
    monitor_id: uuid.UUID,
    query: str | None = Query(default=None, max_length=500),
    unread_only: bool = False,
    sort_order: Literal["asc", "desc"] = "desc",
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    try:
        return service.list_updates(
            monitor_id=monitor_id,
            user_id=current_user.id,
            query=query,
            unread_only=unread_only,
            sort_order=sort_order,
            offset=offset,
            limit=limit,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/items/{update_id}/read",
    response_model=ResearchUpdateReadResponse,
)
def mark_research_update_read(
    update_id: uuid.UUID,
    is_read: bool = Query(default=True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchUpdatesService(db)

    try:
        return service.mark_update_read(
            update_id=update_id,
            user_id=current_user.id,
            is_read=is_read,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
