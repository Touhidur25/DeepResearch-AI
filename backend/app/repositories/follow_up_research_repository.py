
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.follow_up_research import FollowUpResearch
from app.models.research_task import ResearchTask


class FollowUpResearchRepository:
    """
    Handles database operations for follow-up research records.
    """

    def __init__(self, db: Session):
        self.db = db

    def create_follow_up(
        self,
        project_id: uuid.UUID,
        original_task_id: uuid.UUID,
        question: str,
        depth: str,
        mode: str,
        output_language: str,
        max_sources: int,
        additional_instructions: str | None = None,
    ) -> tuple[FollowUpResearch, ResearchTask]:
        """
        Create the follow-up task and its relationship atomically.
        """

        try:
            follow_up_task = ResearchTask(
                project_id=project_id,
                topic=question,
                depth=depth,
                mode=mode,
                output_language=output_language,
                max_sources=max_sources,
                additional_instructions=additional_instructions,
            )

            self.db.add(follow_up_task)
            self.db.flush()

            follow_up = FollowUpResearch(
                project_id=project_id,
                original_task_id=original_task_id,
                follow_up_task_id=follow_up_task.id,
                question=question,
            )

            self.db.add(follow_up)
            self.db.commit()

            self.db.refresh(follow_up)
            self.db.refresh(follow_up_task)

            return follow_up, follow_up_task

        except Exception:
            self.db.rollback()
            raise

    def get_by_follow_up_task(
        self,
        follow_up_task_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> FollowUpResearch | None:
        statement = select(FollowUpResearch).where(
            FollowUpResearch.follow_up_task_id == follow_up_task_id,
            FollowUpResearch.project_id == project_id,
        )

        return self.db.scalar(statement)

    def get_by_original_task(
        self,
        original_task_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> list[FollowUpResearch]:
        statement = (
            select(FollowUpResearch)
            .where(
                FollowUpResearch.original_task_id == original_task_id,
                FollowUpResearch.project_id == project_id,
            )
            .order_by(FollowUpResearch.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def get_all_by_project(
        self,
        project_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[FollowUpResearch]:
        statement = (
            select(FollowUpResearch)
            .where(FollowUpResearch.project_id == project_id)
            .order_by(FollowUpResearch.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())
