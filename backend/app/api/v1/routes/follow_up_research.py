
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.research_task import ResearchTask
from app.models.user import User
from app.schemas.follow_up_research import (
    FollowUpResearchCreate,
    FollowUpResearchListItem,
    FollowUpResearchResponse,
    FollowUpResearchTaskResponse,
)
from app.services.follow_up_research_service import (
    FollowUpOriginalTaskNotCompletedError,
    FollowUpOriginalTaskNotFoundError,
    FollowUpProjectNotFoundError,
    FollowUpResearchResultNotFoundError,
    FollowUpResearchService,
)
from app.services.research_task_dispatch_service import TaskDispatchError
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    tags=["Follow-up Research"],
)


def _validate_original_task(
    db: Session,
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ResearchTask:
    task_service = ResearchTaskService(db)

    try:
        return task_service.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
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


@router.post(
    "/research-projects/{project_id}/tasks/{task_id}/follow-ups",
    response_model=FollowUpResearchTaskResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_follow_up_research(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: FollowUpResearchCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> FollowUpResearchTaskResponse:
    """Create and queue a follow-up research task."""

    _validate_original_task(
        db=db,
        project_id=project_id,
        task_id=task_id,
        user_id=current_user.id,
    )

    service = FollowUpResearchService(db)

    try:
        follow_up, queued_task = service.create_follow_up(
            project_id=project_id,
            original_task_id=task_id,
            user_id=current_user.id,
            follow_up_data=payload,
        )

        return FollowUpResearchTaskResponse(
            follow_up=FollowUpResearchResponse.model_validate(
                follow_up
            ),
            task_id=queued_task.id,
            status=queued_task.status,
        )

    except FollowUpProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found.",
        ) from exc

    except FollowUpOriginalTaskNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original research task not found.",
        ) from exc

    except FollowUpOriginalTaskNotCompletedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except FollowUpResearchResultNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except TaskDispatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get(
    "/research-projects/{project_id}/tasks/{task_id}/follow-ups",
    response_model=list[FollowUpResearchListItem],
)
def list_follow_up_researches(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[FollowUpResearchListItem]:
    """List follow-up researches belonging to an original task."""

    _validate_original_task(
        db=db,
        project_id=project_id,
        task_id=task_id,
        user_id=current_user.id,
    )

    service = FollowUpResearchService(db)

    follow_ups = service.get_follow_ups_for_task(
        project_id=project_id,
        original_task_id=task_id,
    )

    if not follow_ups:
        return []

    follow_up_task_ids = [
        item.follow_up_task_id
        for item in follow_ups
    ]

    statement = select(ResearchTask).where(
        ResearchTask.project_id == project_id,
        ResearchTask.id.in_(follow_up_task_ids),
    )

    tasks = db.scalars(statement).all()

    task_statuses = {
        task.id: task.status
        for task in tasks
    }

    return [
        FollowUpResearchListItem(
            id=item.id,
            original_task_id=item.original_task_id,
            follow_up_task_id=item.follow_up_task_id,
            question=item.question,
            created_at=item.created_at,
            status=task_statuses[item.follow_up_task_id],
        )
        for item in follow_ups
        if item.follow_up_task_id in task_statuses
    ]


@router.get(
    "/research-projects/{project_id}/follow-ups/{follow_up_task_id}",
    response_model=FollowUpResearchResponse,
)
def get_follow_up_research(
    project_id: uuid.UUID,
    follow_up_task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> FollowUpResearchResponse:
    """Retrieve a follow-up relationship by its task ID."""

    _validate_original_task(
        db=db,
        project_id=project_id,
        task_id=follow_up_task_id,
        user_id=current_user.id,
    )

    service = FollowUpResearchService(db)

    follow_up = service.get_follow_up(
        project_id=project_id,
        follow_up_task_id=follow_up_task_id,
    )

    if follow_up is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Follow-up research not found.",
        )

    return FollowUpResearchResponse.model_validate(follow_up)
