
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.citation_explorer import (
    CitationExplorerClaimsResponse,
    CitationExplorerDetail,
    CitationExplorerEvidenceResponse,
    CitationExplorerListResponse,
)
from app.services.citation_explorer_service import (
    CitationExplorerService,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/citations",
    tags=["Citation Explorer"],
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
                "Citation Explorer is available only "
                "for completed research tasks."
            ),
        )

    return task


@router.get(
    "",
    response_model=CitationExplorerListResponse,
)
def list_citations(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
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
        return CitationExplorerService(db).list_citations(
            task_id=task_id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get(
    "/claims",
    response_model=CitationExplorerClaimsResponse,
)
def list_citation_claims(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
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
        return CitationExplorerService(db).list_claims(
            task_id=task_id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get(
    "/{citation_id}",
    response_model=CitationExplorerDetail,
)
def get_citation(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    citation_id: str,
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
        return CitationExplorerService(db).get_citation(
            task_id=task_id,
            citation_id=citation_id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get(
    "/{citation_id}/evidence",
    response_model=CitationExplorerEvidenceResponse,
)
def get_citation_evidence(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    citation_id: str,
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
        return CitationExplorerService(db).get_evidence(
            task_id=task_id,
            citation_id=citation_id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
