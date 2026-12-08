
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.agents.debate_agent import run_debate_agents
from app.models.research_debate import ResearchDebate
from app.repositories.research_debate_repository import (
    ResearchDebateRepository,
)
from app.repositories.research_result_repository import (
    ResearchResultRepository,
)
from app.schemas.research_debate import ResearchDebateCreate
from app.services.research_task_service import (
    ResearchTaskService,
)


class ResearchDebateTaskNotCompletedError(Exception):
    """Raised when debate is requested for an incomplete research task."""


class ResearchResultNotFoundError(Exception):
    """Raised when a completed task has no persisted research result."""


class ResearchDebateNotFoundError(Exception):
    """Raised when a debate session cannot be found."""


class ResearchDebateService:
    """Business logic for research debate sessions."""

    def __init__(self, db: Session):
        self.db = db
        self.debate_repository = ResearchDebateRepository(db)
        self.result_repository = ResearchResultRepository(db)
        self.task_service = ResearchTaskService(db)

    def create_and_run_debate(
        self,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
        debate_data: ResearchDebateCreate,
    ) -> ResearchDebate:
        task = self.task_service.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        if task.status != "completed":
            raise ResearchDebateTaskNotCompletedError(
                "Debate can only be started for a completed research task."
            )

        research_result = self.result_repository.get_by_task(task_id)

        if research_result is None or not isinstance(
            research_result.result,
            dict,
        ):
            raise ResearchResultNotFoundError(
                "Research result is not available for this task."
            )

        debate = self.debate_repository.create(
            task_id=task_id,
            proposition=debate_data.proposition,
            focus=debate_data.focus,
        )

        try:
            debate.status = "running"
            self.debate_repository.update(debate)
            self.db.commit()
            self.db.refresh(debate)

        except Exception:
            self.db.rollback()
            raise

        try:
            result = run_debate_agents(
                topic=task.topic,
                proposition=debate.proposition,
                focus=debate.focus,
                research_result=research_result.result,
            )

            debate.result = result
            debate.status = "completed"
            debate.error_message = None
            debate.completed_at = datetime.now(timezone.utc)

            self.debate_repository.update(debate)
            self.db.commit()
            self.db.refresh(debate)

            return debate

        except Exception:
            self.db.rollback()

            failed_debate = self.debate_repository.get_by_id(
                debate_id=debate.id,
                task_id=task_id,
            )

            if failed_debate is not None:
                failed_debate.status = "failed"
                failed_debate.error_message = (
                    "Debate execution failed. Please try again."
                )

                self.debate_repository.update(failed_debate)
                self.db.commit()
                self.db.refresh(failed_debate)

                return failed_debate

            raise

    def get_debates(
        self,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> dict[str, Any]:
        self.task_service.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        items = self.debate_repository.get_by_task(
            task_id=task_id,
            offset=offset,
            limit=limit,
        )

        total = self.debate_repository.count_by_task(task_id)

        return {
            "items": items,
            "total": total,
            "offset": offset,
            "limit": limit,
        }

    def get_debate(
        self,
        project_id: uuid.UUID,
        task_id: uuid.UUID,
        debate_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResearchDebate:
        self.task_service.get_task(
            task_id=task_id,
            project_id=project_id,
            user_id=user_id,
        )

        debate = self.debate_repository.get_by_id(
            debate_id=debate_id,
            task_id=task_id,
        )

        if debate is None:
            raise ResearchDebateNotFoundError(
                "Research debate not found."
            )

        return debate
