
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.research_conversation import (
    ResearchConversationAskResponse,
    ResearchConversationCreate,
    ResearchConversationDetailResponse,
    ResearchConversationListResponse,
    ResearchConversationMessageCreate,
    ResearchConversationUpdate,
)
from app.services.research_conversation_qa_service import (
    ResearchConversationQAService,
)
from app.services.research_conversation_service import (
    ResearchConversationService,
)
from app.services.research_rag_service import (
    ResearchRAGIndexNotReadyError,
)
from app.services.research_task_service import (
    ResearchProjectNotFoundError,
    ResearchTaskNotFoundError,
    ResearchTaskService,
)


router = APIRouter(
    prefix="/research-projects/{project_id}",
    tags=["Research Conversations"],
)


def _verify_completed_task(
    *,
    db: Session,
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    user_id: uuid.UUID,
):
    task_service = ResearchTaskService(db)

    try:
        task = task_service.get_task(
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

    if task.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conversations are available only for completed research tasks.",
        )

    return task


def _get_conversation_or_404(
    service: ResearchConversationService,
    *,
    conversation_id: uuid.UUID,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
):
    try:
        return service.get_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=user_id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research conversation not found.",
        ) from exc


@router.post(
    "/tasks/{task_id}/conversations",
    response_model=ResearchConversationDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_research_conversation(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: ResearchConversationCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ResearchConversationDetailResponse:
    _verify_completed_task(
        db=db,
        project_id=project_id,
        task_id=task_id,
        user_id=current_user.id,
    )

    service = ResearchConversationService(db)

    conversation = service.create_conversation(
        project_id=project_id,
        task_id=task_id,
        user_id=current_user.id,
        title=payload.title,
    )

    return ResearchConversationDetailResponse.model_validate(
        conversation
    )


@router.get(
    "/tasks/{task_id}/conversations",
    response_model=ResearchConversationListResponse,
)
def list_research_conversations(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ResearchConversationListResponse:
    _verify_completed_task(
        db=db,
        project_id=project_id,
        task_id=task_id,
        user_id=current_user.id,
    )

    service = ResearchConversationService(db)

    conversations, total = service.list_conversations(
        project_id=project_id,
        task_id=task_id,
        user_id=current_user.id,
        offset=offset,
        limit=limit,
    )

    return ResearchConversationListResponse(
        total=total,
        conversations=conversations,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ResearchConversationDetailResponse,
)
def get_research_conversation(
    project_id: uuid.UUID,
    conversation_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ResearchConversationDetailResponse:
    service = ResearchConversationService(db)

    try:
        conversation, messages, _ = service.get_conversation_detail(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=current_user.id,
            offset=offset,
            limit=limit,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research conversation not found.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    response = ResearchConversationDetailResponse.model_validate(
        conversation
    )

    return response.model_copy(
        update={"messages": messages}
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ResearchConversationAskResponse,
    status_code=status.HTTP_200_OK,
)
def ask_research_conversation(
    project_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: ResearchConversationMessageCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ResearchConversationAskResponse:
    service = ResearchConversationQAService(db)

    try:
        return service.ask(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=current_user.id,
            question=payload.question,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research conversation not found.",
        ) from exc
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
    except ResearchRAGIndexNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research index is not ready yet. Please try again later.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ResearchConversationDetailResponse,
)
def update_research_conversation(
    project_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: ResearchConversationUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ResearchConversationDetailResponse:
    service = ResearchConversationService(db)

    try:
        conversation = service.update_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=current_user.id,
            title=payload.title,
            status=payload.status,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research conversation not found.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return ResearchConversationDetailResponse.model_validate(
        conversation
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_research_conversation(
    project_id: uuid.UUID,
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Response:
    service = ResearchConversationService(db)

    try:
        service.delete_conversation(
            conversation_id=conversation_id,
            project_id=project_id,
            user_id=current_user.id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research conversation not found.",
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
