
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_agent_run import (
    ResearchAgentRunListResponse,
    ResearchAgentRunResponse,
)
from app.services.research_agent_run_service import (
    ResearchAgentProjectNotFoundError,
    ResearchAgentRunNotFoundError,
    ResearchAgentRunService,
    ResearchAgentTaskNotFoundError,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/agent-runs",
    tags=["Research Agent Monitor"],
)


@router.get(
    "",
    response_model=ResearchAgentRunListResponse,
    status_code=status.HTTP_200_OK,
)
def get_agent_runs(
    project_id: UUID,
    task_id: UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchAgentRunService(db)

    try:
        runs, total = service.get_runs(
            project_id=project_id,
            task_id=task_id,
            user_id=current_user.id,
            offset=offset,
            limit=limit,
        )
    except ResearchAgentProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found.",
        )
    except ResearchAgentTaskNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        )

    return ResearchAgentRunListResponse(
        task_id=task_id,
        total=total,
        runs=runs,
    )


@router.get(
    "/{run_id}",
    response_model=ResearchAgentRunResponse,
    status_code=status.HTTP_200_OK,
)
def get_agent_run(
    project_id: UUID,
    task_id: UUID,
    run_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchAgentRunService(db)

    try:
        return service.get_run(
            project_id=project_id,
            task_id=task_id,
            run_id=run_id,
            user_id=current_user.id,
        )
    except ResearchAgentProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found.",
        )
    except ResearchAgentTaskNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        )
    except ResearchAgentRunNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent execution record not found.",
        )
