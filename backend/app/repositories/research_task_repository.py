
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_task import ResearchTask


class ResearchTaskRepository:
    """
    Handles database operations related to research tasks.
    """

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        project_id: uuid.UUID,
        topic: str,
        depth: str,
        mode: str,
        output_language: str,
        max_sources: int,
        additional_instructions: str | None = None,
    ) -> ResearchTask:
        task = ResearchTask(
            project_id=project_id,
            topic=topic,
            depth=depth,
            mode=mode,
            output_language=output_language,
            max_sources=max_sources,
            additional_instructions=additional_instructions,
        )

        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)

        return task

    def get_by_id(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> ResearchTask | None:
        statement = select(ResearchTask).where(
            ResearchTask.id == task_id,
            ResearchTask.project_id == project_id,
        )

        return self.db.scalar(statement)

    def get_by_id_for_update(
        self,
        task_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> ResearchTask | None:
        """
        Retrieve a task with a database row-level lock.

        This prevents concurrent lifecycle updates from
        modifying the same task simultaneously.
        """

        statement = (
            select(ResearchTask)
            .where(
                ResearchTask.id == task_id,
                ResearchTask.project_id == project_id,
            )
            .with_for_update()
        )

        return self.db.scalar(statement)

    def get_all_by_project(
        self,
        project_id: uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[ResearchTask]:
        statement = (
            select(ResearchTask)
            .where(ResearchTask.project_id == project_id)
            .order_by(ResearchTask.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        task: ResearchTask,
    ) -> ResearchTask:
        self.db.commit()
        self.db.refresh(task)

        return task

    def delete(
        self,
        task: ResearchTask,
    ) -> None:
        self.db.delete(task)
        self.db.commit()
