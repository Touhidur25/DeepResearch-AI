
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.follow_up_research import FollowUpResearch
from app.models.research_result import ResearchResult
from app.models.user import User
from app.schemas.follow_up_comparison import (
    FollowUpComparisonResponse,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/follow-ups",
    tags=["Follow-up Research"],
)


@router.get(
    "/{follow_up_task_id}/comparison",
    response_model=FollowUpComparisonResponse,
)
def get_follow_up_comparison(
    project_id: UUID,
    follow_up_task_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> FollowUpComparisonResponse:
    """Retrieve persisted comparison results for a follow-up task."""

    task_service = ResearchTaskService(db)

    try:
        follow_up_task = task_service.get_task(
            task_id=follow_up_task_id,
            project_id=project_id,
            user_id=current_user.id,
        )
    except (
        ResearchProjectNotFoundError,
        ResearchTaskNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Follow-up research task not found.",
        ) from exc

    if follow_up_task.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Follow-up research is not completed yet.",
        )

    follow_up_statement = select(FollowUpResearch).where(
        FollowUpResearch.project_id == project_id,
        FollowUpResearch.follow_up_task_id == follow_up_task_id,
    )

    follow_up = db.scalar(follow_up_statement)

    if follow_up is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Follow-up research relationship not found.",
        )

    result_statement = select(ResearchResult).where(
        ResearchResult.task_id == follow_up_task_id
    )

    research_result = db.scalar(result_statement)

    if research_result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Follow-up research result is not available yet.",
        )

    result_payload = research_result.result

    if not isinstance(result_payload, dict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Follow-up research result is invalid.",
        )

    comparison = result_payload.get("follow_up_comparison")

    if not isinstance(comparison, dict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Follow-up comparison is not available.",
        )

    return FollowUpComparisonResponse(
        project_id=project_id,
        original_task_id=follow_up.original_task_id,
        follow_up_task_id=follow_up_task_id,
        task_status=follow_up_task.status,
        comparison=comparison,
        comparison_completed=bool(
            result_payload.get(
                "follow_up_comparison_completed",
                False,
            )
        ),
        comparison_error=result_payload.get(
            "follow_up_comparison_error",
            "",
        ) or "",
    )
