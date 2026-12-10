
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.academic_papers import (
    AcademicPaperSearchRequest,
    AcademicPaperSearchResponse,
)
from app.services.academic_paper_service import (
    AcademicPaperSearchValidationError,
    search_academic_papers,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix=(
        "/research-projects/{project_id}/tasks/"
        "{task_id}/academic-papers"
    ),
    tags=["Academic Paper Search"],
)


@router.post(
    "/search",
    response_model=AcademicPaperSearchResponse,
)
def search_task_academic_papers(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    search_data: AcademicPaperSearchRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    task_service = ResearchTaskService(db)

    try:
        task = task_service.get_task(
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

    query = search_data.query or task.topic

    try:
        result = search_academic_papers(
            query=query,
            from_year=search_data.from_year,
            to_year=search_data.to_year,
            providers=search_data.providers,
            limit=search_data.limit,
            offset=search_data.offset,
        )

    except AcademicPaperSearchValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return AcademicPaperSearchResponse(**result)
