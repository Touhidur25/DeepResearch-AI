import uuid

from fastapi import (
    APIRouter,
    Body,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.document_analysis import (
    DocumentAnalysisRequest,
    DocumentAnalysisResponse,
    DocumentAnalysisStatusResponse,
)
from app.schemas.research_documents import (
    ResearchDocumentDeleteResponse,
    ResearchDocumentDetail,
    ResearchDocumentListResponse,
    ResearchDocumentResponse,
)
from app.services.research_document_analysis_service import (
    ResearchDocumentAnalysisNotFoundError,
    ResearchDocumentAnalysisService,
    ResearchDocumentAnalysisValidationError,
)
from app.services.research_document_service import (
    MAX_DOCUMENT_SIZE,
    ResearchDocumentDuplicateError,
    ResearchDocumentNotFoundError,
    ResearchDocumentService,
    ResearchDocumentValidationError,
    ResearchProjectNotFoundError,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/documents",
    tags=["Research Documents"],
)


@router.post(
    "",
    response_model=ResearchDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_research_document(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    content = await file.read(MAX_DOCUMENT_SIZE + 1)

    try:
        service = ResearchDocumentService(db)

        return service.upload_document(
            project_id=project_id,
            user_id=current_user.id,
            filename=file.filename,
            content_type=file.content_type,
            content=content,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ResearchDocumentDuplicateError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ResearchDocumentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    finally:
        await file.close()


@router.get(
    "",
    response_model=ResearchDocumentListResponse,
)
def list_research_documents(
    project_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchDocumentService(db)

    try:
        documents, total = service.list_documents(
            project_id=project_id,
            user_id=current_user.id,
            offset=offset,
            limit=limit,
        )

        return ResearchDocumentListResponse(
            items=documents,
            total=total,
            offset=offset,
            limit=limit,
        )

    except ResearchProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/{document_id}",
    response_model=ResearchDocumentDetail,
)
def get_research_document(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchDocumentService(db)

    try:
        return service.get_document(
            document_id=document_id,
            project_id=project_id,
            user_id=current_user.id,
        )

    except ResearchDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{document_id}",
    response_model=ResearchDocumentDeleteResponse,
)
def delete_research_document(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchDocumentService(db)

    try:
        service.delete_document(
            document_id=document_id,
            project_id=project_id,
            user_id=current_user.id,
        )

        return ResearchDocumentDeleteResponse(
            message="Research document deleted successfully.",
            document_id=document_id,
        )

    except ResearchDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "/{document_id}/analyze",
    response_model=DocumentAnalysisResponse,
)
def analyze_research_document(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    request: DocumentAnalysisRequest = Body(
        default=DocumentAnalysisRequest()
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Analyze an uploaded PDF/DOCX and persist its evidence-grounded result."""

    service = ResearchDocumentAnalysisService(db)

    try:
        return service.analyze_document(
            document_id=document_id,
            project_id=project_id,
            user_id=current_user.id,
            force_refresh=request.force_refresh,
        )

    except ResearchDocumentAnalysisNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ResearchDocumentAnalysisValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get(
    "/{document_id}/analysis",
    response_model=DocumentAnalysisResponse,
)
def get_research_document_analysis(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Return the previously saved analysis for an uploaded document."""

    service = ResearchDocumentAnalysisService(db)

    try:
        return service.get_analysis(
            document_id=document_id,
            project_id=project_id,
            user_id=current_user.id,
        )

    except ResearchDocumentAnalysisNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/{document_id}/analysis/status",
    response_model=DocumentAnalysisStatusResponse,
)
def get_research_document_analysis_status(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Return whether an uploaded document already has a saved analysis."""

    service = ResearchDocumentAnalysisService(db)

    try:
        return service.get_analysis_status(
            document_id=document_id,
            project_id=project_id,
            user_id=current_user.id,
        )

    except ResearchDocumentAnalysisNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc