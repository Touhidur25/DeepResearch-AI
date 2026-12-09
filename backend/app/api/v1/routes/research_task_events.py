
import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import SessionLocal, get_db
from app.models.user import User
from app.schemas.research_task_event import ResearchTaskEventResponse
from app.services.research_task_event_service import (
    ResearchProjectNotFoundError,
    ResearchTaskEventNotFoundError,
    ResearchTaskEventService,
    ResearchTaskNotFoundError,
)


router = APIRouter(
    prefix="/research-projects/{project_id}/tasks/{task_id}/events",
    tags=["Research Task Events"],
)

SSE_POLL_INTERVAL_SECONDS = 2
SSE_HEARTBEAT_INTERVAL_SECONDS = 15
SSE_BATCH_SIZE = 100

TERMINAL_TASK_STATUSES = {
    "completed",
    "failed",
    "cancelled",
}


def _load_event_batch(
    task_id: uuid.UUID,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    last_event_id: uuid.UUID | None,
) -> tuple[list[dict], str]:
    """
    Load one batch using a short-lived database session.

    The session is always closed before returning to the stream.
    """

    db = SessionLocal()

    try:
        service = ResearchTaskEventService(db)

        events, task_status = service.get_events_after(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
            last_event_id=last_event_id,
            limit=SSE_BATCH_SIZE,
        )

        serialized_events = [
            ResearchTaskEventResponse.model_validate(event).model_dump(
                mode="json"
            )
            for event in events
        ]

        return serialized_events, task_status

    finally:
        db.close()


def _format_sse_event(event_data: dict) -> str:
    """
    Convert one persisted research event into an SSE frame.
    """

    event_id = str(event_data["id"])
    event_type = str(event_data["event_type"]).replace("\n", "")
    payload = json.dumps(
        event_data,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return (
        f"id: {event_id}\n"
        f"event: {event_type}\n"
        f"data: {payload}\n\n"
    )


async def _research_event_stream(
    request: Request,
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    user_id: uuid.UUID,
    last_event_id: uuid.UUID | None,
) -> AsyncIterator[str]:
    """
    Stream persisted task events and periodically check for new events.

    Each database poll uses its own short-lived session.
    """

    cursor = last_event_id
    last_heartbeat = time.monotonic()

    while True:
        if await request.is_disconnected():
            break

        events, task_status = await asyncio.to_thread(
            _load_event_batch,
            task_id,
            project_id,
            user_id,
            cursor,
        )

        if events:
            for event_data in events:
                yield _format_sse_event(event_data)

                cursor = uuid.UUID(str(event_data["id"]))

            # Fetch the next batch immediately if the previous one
            # contained the maximum number of events.
            if len(events) >= SSE_BATCH_SIZE:
                continue

        elif task_status in TERMINAL_TASK_STATUSES:
            break

        now = time.monotonic()

        if now - last_heartbeat >= SSE_HEARTBEAT_INTERVAL_SECONDS:
            yield ": heartbeat\n\n"
            last_heartbeat = now

        await asyncio.sleep(SSE_POLL_INTERVAL_SECONDS)


@router.get(
    "",
    response_model=list[ResearchTaskEventResponse],
)
def get_research_task_events(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskEventService(db)

    try:
        return service.get_events(
            task_id=task_id,
            project_id=project_id,
            user_id=current_user.id,
            offset=offset,
            limit=limit,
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


@router.get("/stream")
async def stream_research_task_events(
    request: Request,
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    last_event_id: uuid.UUID | None = Header(
        default=None,
        alias="Last-Event-ID",
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Stream research task events using Server-Sent Events.

    Reconnection is supported through the Last-Event-ID header.
    """

    service = ResearchTaskEventService(db)

    try:
        # Validate project ownership, task ownership and cursor
        # before starting the streaming response.
        service.get_events_after(
            task_id=task_id,
            project_id=project_id,
            user_id=current_user.id,
            last_event_id=last_event_id,
            limit=1,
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

    except ResearchTaskEventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return StreamingResponse(
        _research_event_stream(
            request=request,
            project_id=project_id,
            task_id=task_id,
            user_id=current_user.id,
            last_event_id=last_event_id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/{event_id}",
    response_model=ResearchTaskEventResponse,
)
def get_research_task_event(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    service = ResearchTaskEventService(db)

    try:
        return service.get_event(
            event_id=event_id,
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

    except ResearchTaskEventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
