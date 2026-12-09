
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_result import ResearchResult
from app.models.research_task import ResearchTask
from app.repositories.follow_up_research_repository import (
    FollowUpResearchRepository,
)
from app.repositories.research_project_repository import (
    ResearchProjectRepository,
)
from app.repositories.research_task_repository import (
    ResearchTaskRepository,
)
from app.schemas.follow_up_research import FollowUpResearchCreate
from app.services.research_task_dispatch_service import (
    ResearchTaskDispatchService,
)


class FollowUpProjectNotFoundError(Exception):
    """Raised when the project does not exist or belong to the user."""


class FollowUpOriginalTaskNotFoundError(Exception):
    """Raised when the original research task cannot be found."""


class FollowUpOriginalTaskNotCompletedError(Exception):
    """Raised when the original research task is not completed."""


class FollowUpResearchResultNotFoundError(Exception):
    """Raised when the original research result is unavailable."""


class FollowUpResearchService:
    """
    Coordinates follow-up research creation and dispatch.
    """

    def __init__(self, db: Session):
        self.db = db

        self.project_repository = ResearchProjectRepository(db)
        self.task_repository = ResearchTaskRepository(db)
        self.follow_up_repository = FollowUpResearchRepository(db)

        self.dispatch_service = ResearchTaskDispatchService(db)

    def create_follow_up(
        self,
        project_id: uuid.UUID,
        original_task_id: uuid.UUID,
        user_id: uuid.UUID,
        follow_up_data: FollowUpResearchCreate,
    ) -> tuple[object, ResearchTask]:
        """
        Create and queue a follow-up research task.

        The original task must belong to the user's project,
        be completed, and have a persisted research result.
        """

        project = self.project_repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise FollowUpProjectNotFoundError(
                "Research project not found."
            )

        original_task = self.task_repository.get_by_id(
            task_id=original_task_id,
            project_id=project_id,
        )

        if original_task is None:
            raise FollowUpOriginalTaskNotFoundError(
                "Original research task not found."
            )

        if original_task.status != "completed":
            raise FollowUpOriginalTaskNotCompletedError(
                "Follow-up research can only be created "
                "from a completed research task."
            )

        result_statement = select(ResearchResult).where(
            ResearchResult.task_id == original_task_id,
        )

        research_result = self.db.scalar(result_statement)

        if research_result is None:
            raise FollowUpResearchResultNotFoundError(
                "The original research result is not available."
            )

        try:
            follow_up, follow_up_task = (
                self.follow_up_repository.create_follow_up(
                    project_id=project_id,
                    original_task_id=original_task_id,
                    question=follow_up_data.question,
                    depth=(
                        follow_up_data.depth
                        or original_task.depth
                    ),
                    mode=(
                        follow_up_data.mode
                        or original_task.mode
                    ),
                    output_language=(
                        follow_up_data.output_language
                        or original_task.output_language
                    ),
                    max_sources=(
                        follow_up_data.max_sources
                        if follow_up_data.max_sources is not None
                        else original_task.max_sources
                    ),
                    additional_instructions=(
                        follow_up_data.additional_instructions
                    ),
                )
            )

        except Exception:
            self.db.rollback()
            raise

        queued_task = self.dispatch_service.queue_task(
            task_id=follow_up_task.id,
            project_id=project_id,
            user_id=user_id,
        )

        return follow_up, queued_task

    def get_follow_up(
        self,
        project_id: uuid.UUID,
        follow_up_task_id: uuid.UUID,
    ):
        return self.follow_up_repository.get_by_follow_up_task(
            follow_up_task_id=follow_up_task_id,
            project_id=project_id,
        )

    def get_follow_ups_for_task(
        self,
        project_id: uuid.UUID,
        original_task_id: uuid.UUID,
    ):
        original_task = self.task_repository.get_by_id(
            task_id=original_task_id,
            project_id=project_id,
        )

        if original_task is None:
            raise FollowUpOriginalTaskNotFoundError(
                "Original research task not found."
            )

        return self.follow_up_repository.get_by_original_task(
            original_task_id=original_task_id,
            project_id=project_id,
        )
