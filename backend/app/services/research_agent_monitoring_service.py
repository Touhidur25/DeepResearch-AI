
import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.research_agent_run import ResearchAgentRun
from app.models.research_task_event import ResearchTaskEvent


logger = logging.getLogger(__name__)

SUMMARY_MAX_LENGTH = 1500
ERROR_MAX_LENGTH = 2000


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _safe_json(value: Any) -> str:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        )
    except (TypeError, ValueError):
        return str(value)


def _compact_summary(value: Any, max_length: int = SUMMARY_MAX_LENGTH) -> str:
    if value is None:
        return ""

    summary = value if isinstance(value, str) else _safe_json(value)

    if len(summary) > max_length:
        return summary[: max_length - 3] + "..."

    return summary


def _extract_token_usage(output: Any) -> dict[str, int | None]:
    if not isinstance(output, dict):
        return {
            "prompt_tokens": None,
            "completion_tokens": None,
            "total_tokens": None,
        }

    usage = output.get("usage_metadata")

    if not isinstance(usage, dict):
        response_metadata = output.get("response_metadata")
        if isinstance(response_metadata, dict):
            usage = response_metadata.get("token_usage")

    if not isinstance(usage, dict):
        return {
            "prompt_tokens": None,
            "completion_tokens": None,
            "total_tokens": None,
        }

    def valid_count(value: Any) -> int | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, int) and value >= 0:
            return value
        return None

    prompt_tokens = valid_count(
        usage.get("input_tokens", usage.get("prompt_tokens"))
    )
    completion_tokens = valid_count(
        usage.get("output_tokens", usage.get("completion_tokens"))
    )
    total_tokens = valid_count(usage.get("total_tokens"))

    if total_tokens is None and (
        prompt_tokens is not None or completion_tokens is not None
    ):
        total_tokens = (prompt_tokens or 0) + (completion_tokens or 0)

    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }


def _build_input_summary(state: dict[str, Any]) -> str:
    if not isinstance(state, dict):
        return _compact_summary(state)

    summary: dict[str, Any] = {}

    allowed_fields = (
        "topic",
        "research_topic",
        "depth",
        "research_mode",
        "mode",
        "output_language",
        "max_sources",
        "project_id",
        "task_id",
        "follow_up_context",
        "project_memory_count",
    )

    for field in allowed_fields:
        value = state.get(field)
        if value is not None:
            summary[field] = value

    count_fields = (
        "sources",
        "extracted_sources",
        "verified_findings",
        "research_questions",
        "evidence_gaps",
    )

    for field in count_fields:
        value = state.get(field)
        if isinstance(value, (list, tuple, set, dict)):
            summary[f"{field}_count"] = len(value)

    return _compact_summary(summary)


def _build_output_summary(output: Any) -> str:
    if not isinstance(output, dict):
        return _compact_summary(output)

    summary: dict[str, Any] = {}

    count_fields = {
        "sources",
        "extracted_sources",
        "verified_findings",
        "research_questions",
        "evidence_gaps",
        "entities",
        "relationships",
        "hypotheses",
        "research_gap_recommendations",
    }

    summary_fields = {
        "current_stage",
        "stage",
        "status",
        "message",
        "error",
        "overall_assessment",
        "summary",
    }

    for key, value in output.items():
        if key in count_fields and isinstance(
            value, (list, tuple, set, dict)
        ):
            summary[f"{key}_count"] = len(value)
        elif key in summary_fields:
            summary[key] = value

    return _compact_summary(summary)


class ResearchAgentMonitoringService:
    """
    Persists individual agent executions and emits task events.

    Monitoring failures are isolated from the research pipeline.
    Each lifecycle operation uses its own database session.
    """

    def __init__(self, session_factory: Any = None) -> None:
        self.session_factory = session_factory or SessionLocal

    @staticmethod
    def _add_event(
        session: Session,
        *,
        task_id: UUID,
        event_type: str,
        status: str,
        message: str,
        event_data: dict[str, Any],
    ) -> None:
        event = ResearchTaskEvent(
            task_id=task_id,
            event_type=event_type,
            status=status,
            message=message,
            progress=None,
            event_data=event_data,
        )
        session.add(event)

    def start_run(
        self,
        *,
        task_id: UUID,
        agent_name: str,
        agent_role: str,
        execution_type: str,
        current_activity: str,
        input_state: dict[str, Any],
    ) -> UUID | None:
        session: Session | None = None

        try:
            session = self.session_factory()

            run = ResearchAgentRun(
                task_id=task_id,
                agent_name=agent_name,
                agent_role=agent_role,
                execution_type=execution_type,
                status="running",
                current_activity=current_activity,
                input_summary=_build_input_summary(input_state),
                output_summary=None,
                error_message=None,
                error_type=None,
                prompt_tokens=None,
                completion_tokens=None,
                total_tokens=None,
                started_at=_utc_now(),
                completed_at=None,
                duration_ms=None,
                run_metadata={},
            )

            session.add(run)
            session.flush()

            self._add_event(
                session,
                task_id=task_id,
                event_type="agent_started",
                status="running",
                message=f"{agent_role} started.",
                event_data={
                    "agent_run_id": str(run.id),
                    "agent_name": agent_name,
                    "agent_role": agent_role,
                    "execution_type": execution_type,
                    "current_activity": current_activity,
                },
            )

            run_id = run.id
            session.commit()

            return run_id

        except Exception:
            if session is not None:
                session.rollback()

            logger.exception(
                "Could not persist agent start: task_id=%s agent=%s",
                task_id,
                agent_name,
            )
            return None

        finally:
            if session is not None:
                session.close()

    def complete_run(
        self,
        *,
        run_id: UUID | None,
        task_id: UUID,
        agent_name: str,
        agent_role: str,
        output: Any,
        duration_ms: int,
    ) -> None:
        if run_id is None:
            return

        session: Session | None = None

        try:
            session = self.session_factory()

            run = (
                session.query(ResearchAgentRun)
                .filter(
                    ResearchAgentRun.id == run_id,
                    ResearchAgentRun.task_id == task_id,
                )
                .first()
            )

            if run is None:
                logger.warning(
                    "Agent run missing during completion: %s",
                    run_id,
                )
                return

            usage = _extract_token_usage(output)

            run.status = "completed"
            run.current_activity = "Completed"
            run.output_summary = _build_output_summary(output)
            run.completed_at = _utc_now()
            run.duration_ms = max(0, int(duration_ms))
            run.prompt_tokens = usage["prompt_tokens"]
            run.completion_tokens = usage["completion_tokens"]
            run.total_tokens = usage["total_tokens"]

            self._add_event(
                session,
                task_id=task_id,
                event_type="agent_completed",
                status="completed",
                message=f"{agent_role} completed.",
                event_data={
                    "agent_run_id": str(run_id),
                    "agent_name": agent_name,
                    "agent_role": agent_role,
                    "duration_ms": run.duration_ms,
                    "token_usage": usage,
                },
            )

            session.commit()

        except Exception:
            if session is not None:
                session.rollback()

            logger.exception(
                "Could not persist agent completion: run_id=%s",
                run_id,
            )

        finally:
            if session is not None:
                session.close()

    def fail_run(
        self,
        *,
        run_id: UUID | None,
        task_id: UUID,
        agent_name: str,
        agent_role: str,
        error: Exception,
        duration_ms: int,
    ) -> None:
        if run_id is None:
            return

        session: Session | None = None

        try:
            session = self.session_factory()

            run = (
                session.query(ResearchAgentRun)
                .filter(
                    ResearchAgentRun.id == run_id,
                    ResearchAgentRun.task_id == task_id,
                )
                .first()
            )

            if run is None:
                logger.warning(
                    "Agent run missing during failure: %s",
                    run_id,
                )
                return

            run.status = "failed"
            run.current_activity = "Failed"
            run.error_type = type(error).__name__
            run.error_message = str(error)[:ERROR_MAX_LENGTH]
            run.completed_at = _utc_now()
            run.duration_ms = max(0, int(duration_ms))

            self._add_event(
                session,
                task_id=task_id,
                event_type="agent_failed",
                status="failed",
                message=f"{agent_role} failed.",
                event_data={
                    "agent_run_id": str(run_id),
                    "agent_name": agent_name,
                    "agent_role": agent_role,
                    "error_type": type(error).__name__,
                    "error_message": str(error)[:ERROR_MAX_LENGTH],
                    "duration_ms": run.duration_ms,
                },
            )

            session.commit()

        except Exception:
            if session is not None:
                session.rollback()

            logger.exception(
                "Could not persist agent failure: run_id=%s",
                run_id,
            )

        finally:
            if session is not None:
                session.close()
