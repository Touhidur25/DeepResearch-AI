
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_task import ResearchTaskResponse
from app.services.research_task_dispatch_service import (
    ResearchTaskDispatchService,
    TaskDispatchError,
)
from app.services.research_task_lifecycle_service import (
    InvalidTaskTransitionError,
    ResearchProjectNotFoundError as LifecycleProjectNotFoundError,
    ResearchTaskLifecycleService,
    ResearchTaskNotFoundError as LifecycleTaskNotFoundError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError as TaskProjectNotFoundError,
    ResearchTaskNotFoundError as TaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}",
    tags=["Research Task Lifecycle"],
)


@router.post(
    "/queue",
    response_model=ResearchTaskResponse,
)
def queue_research_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskDispatchService(db)

    try:
        return service.queue_task(
            task_id=task_id,
            project_id=project_id,
            user_id=current_user.id,
        )

    except LifecycleProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except LifecycleTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except InvalidTaskTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except TaskDispatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.post(
    "/cancel",
    response_model=ResearchTaskResponse,
)
def cancel_research_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskLifecycleService(db)

    try:
        return service.transition_task(
            task_id=task_id,
            project_id=project_id,
            user_id=current_user.id,
            new_status="cancelled",
            message="Research task has been cancelled.",
        )

    except LifecycleProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except LifecycleTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except InvalidTaskTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get("/progress")
def get_research_task_progress(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskService(db)

    try:
        task = service.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=current_user.id,
        )

        return {
            "task_id": task.id,
            "status": task.status,
            "progress": task.progress,
        }

    except TaskProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except TaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
