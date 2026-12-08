
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.knowledge_graph_api import (
    KnowledgeGraphEntityListResponse,
    KnowledgeGraphEntityResponse,
    KnowledgeGraphOverviewResponse,
    KnowledgeGraphRelationshipListResponse,
    KnowledgeGraphRelationshipResponse,
)
from app.services.knowledge_graph_query_service import (
    KnowledgeGraphEntityNotFoundError,
    KnowledgeGraphQueryService,
    KnowledgeGraphRelationshipNotFoundError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/knowledge-graph",
    tags=["Knowledge Graph"],
)


def verify_task_ownership(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User,
    db: Session,
) -> None:
    task_service = ResearchTaskService(db)

    task_service.get_task(
        task_id=task_id,
        project_id=project_id,
        user_id=current_user.id,
    )


@router.get(
    "",
    response_model=KnowledgeGraphOverviewResponse,
)
def get_knowledge_graph_overview(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    try:
        verify_task_ownership(
            project_id=project_id,
            task_id=task_id,
            current_user=current_user,
            db=db,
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

    service = KnowledgeGraphQueryService(db)

    return service.get_overview(task_id)


@router.get(
    "/entities",
    response_model=KnowledgeGraphEntityListResponse,
)
def get_knowledge_graph_entities(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    entity_type: str | None = Query(default=None, min_length=1, max_length=30),
    search: str | None = Query(default=None, min_length=1, max_length=300),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    try:
        verify_task_ownership(
            project_id=project_id,
            task_id=task_id,
            current_user=current_user,
            db=db,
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

    service = KnowledgeGraphQueryService(db)

    return service.get_entities(
        task_id=task_id,
        offset=offset,
        limit=limit,
        entity_type=entity_type,
        search=search,
    )


@router.get(
    "/entities/{entity_id}",
    response_model=KnowledgeGraphEntityResponse,
)
def get_knowledge_graph_entity(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    entity_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    try:
        verify_task_ownership(
            project_id=project_id,
            task_id=task_id,
            current_user=current_user,
            db=db,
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

    service = KnowledgeGraphQueryService(db)

    try:
        return service.get_entity(
            task_id=task_id,
            entity_id=entity_id,
        )

    except KnowledgeGraphEntityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/relationships",
    response_model=KnowledgeGraphRelationshipListResponse,
)
def get_knowledge_graph_relationships(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    relation_type: str | None = Query(
        default=None,
        min_length=1,
        max_length=80,
    ),
    entity_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    try:
        verify_task_ownership(
            project_id=project_id,
            task_id=task_id,
            current_user=current_user,
            db=db,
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

    service = KnowledgeGraphQueryService(db)

    return service.get_relationships(
        task_id=task_id,
        offset=offset,
        limit=limit,
        relation_type=relation_type,
        entity_id=entity_id,
    )


@router.get(
    "/relationships/{relationship_id}",
    response_model=KnowledgeGraphRelationshipResponse,
)
def get_knowledge_graph_relationship(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    relationship_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    try:
        verify_task_ownership(
            project_id=project_id,
            task_id=task_id,
            current_user=current_user,
            db=db,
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

    service = KnowledgeGraphQueryService(db)

    try:
        return service.get_relationship(
            task_id=task_id,
            relationship_id=relationship_id,
        )

    except KnowledgeGraphRelationshipNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
