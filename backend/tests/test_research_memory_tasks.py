
import uuid
from types import SimpleNamespace

import pytest

from app.models.research_task import ResearchTask
from app.workers import research_memory_tasks


class FakeDatabase:
    def __init__(self, task=None):
        self.task = task
        self.closed = False
        self.rollback_called = False

    def get(self, model, task_id):
        if model is ResearchTask:
            return self.task

        return None

    def rollback(self):
        self.rollback_called = True

    def close(self):
        self.closed = True


class FakeResearchResultRepository:
    def __init__(self, db, research_result=None):
        self.db = db
        self.research_result = research_result
        self.requested_task_id = None

    def get_by_task(self, task_id):
        self.requested_task_id = task_id
        return self.research_result


class FakeResearchMemoryIndexingService:
    instances = []

    def __init__(self, db, error=None):
        self.db = db
        self.error = error
        self.received_arguments = None
        self.__class__.instances.append(self)

    def index_research_memory(
        self,
        project_id,
        task_id,
        research_result,
        task_topic,
    ):
        self.received_arguments = {
            "project_id": project_id,
            "task_id": task_id,
            "research_result": research_result,
            "task_topic": task_topic,
        }

        if self.error is not None:
            raise self.error

        return {
            "status": "completed",
            "project_id": str(project_id),
            "task_id": str(task_id),
            "memory_count": 3,
            "inserted_count": 3,
        }


@pytest.fixture
def memory_worker_environment(monkeypatch):
    task_id = uuid.uuid4()
    project_id = uuid.uuid4()

    task = SimpleNamespace(
        id=task_id,
        project_id=project_id,
        topic="Artificial Intelligence",
        status="completed",
    )

    research_result_payload = {
        "topic": "Artificial Intelligence",
        "verified_findings": [
            {
                "finding": "AI supports research workflows.",
                "verification_status": "verified",
            }
        ],
    }

    research_result = SimpleNamespace(
        result=research_result_payload,
    )

    db = FakeDatabase(task=task)

    repository = FakeResearchResultRepository(
        db=db,
        research_result=research_result,
    )

    FakeResearchMemoryIndexingService.instances = []

    monkeypatch.setattr(
        research_memory_tasks,
        "SessionLocal",
        lambda: db,
    )

    monkeypatch.setattr(
        research_memory_tasks,
        "ResearchResultRepository",
        lambda session: repository,
    )

    monkeypatch.setattr(
        research_memory_tasks,
        "ResearchMemoryIndexingService",
        FakeResearchMemoryIndexingService,
    )

    return SimpleNamespace(
        task_id=task_id,
        project_id=project_id,
        task=task,
        db=db,
        repository=repository,
        research_result_payload=research_result_payload,
    )


def test_memory_worker_indexes_completed_research_result(
    memory_worker_environment,
):
    environment = memory_worker_environment

    result = research_memory_tasks.index_research_memory_task.run(
        str(environment.task_id)
    )

    assert result["status"] == "completed"
    assert result["memory_count"] == 3
    assert result["inserted_count"] == 3

    assert result["project_id"] == str(environment.project_id)
    assert result["task_id"] == str(environment.task_id)

    service = FakeResearchMemoryIndexingService.instances[0]

    assert service.received_arguments == {
        "project_id": environment.project_id,
        "task_id": environment.task_id,
        "research_result": environment.research_result_payload,
        "task_topic": "Artificial Intelligence",
    }

    assert environment.repository.requested_task_id == (
        environment.task_id
    )

    assert environment.db.rollback_called is False
    assert environment.db.closed is True


def test_memory_worker_rejects_missing_research_task(
    memory_worker_environment,
):
    environment = memory_worker_environment
    environment.db.task = None

    with pytest.raises(
        RuntimeError,
        match="Research task could not be found",
    ):
        research_memory_tasks.index_research_memory_task.run(
            str(environment.task_id)
        )

    assert environment.db.rollback_called is True
    assert environment.db.closed is True

    assert FakeResearchMemoryIndexingService.instances == []


def test_memory_worker_rejects_incomplete_research_task(
    memory_worker_environment,
):
    environment = memory_worker_environment
    environment.task.status = "running"

    with pytest.raises(
        RuntimeError,
        match="must be completed",
    ):
        research_memory_tasks.index_research_memory_task.run(
            str(environment.task_id)
        )

    assert environment.db.rollback_called is True
    assert environment.db.closed is True

    assert FakeResearchMemoryIndexingService.instances == []


def test_memory_worker_rejects_missing_research_result(
    monkeypatch,
    memory_worker_environment,
):
    environment = memory_worker_environment

    monkeypatch.setattr(
        research_memory_tasks,
        "ResearchResultRepository",
        lambda session: FakeResearchResultRepository(
            db=session,
            research_result=None,
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="research result could not be found",
    ):
        research_memory_tasks.index_research_memory_task.run(
            str(environment.task_id)
        )

    assert environment.db.rollback_called is True
    assert environment.db.closed is True

    assert FakeResearchMemoryIndexingService.instances == []


def test_memory_worker_rejects_invalid_result_payload(
    monkeypatch,
    memory_worker_environment,
):
    environment = memory_worker_environment

    repository = FakeResearchResultRepository(
        db=environment.db,
        research_result=SimpleNamespace(
            result=["invalid", "research", "result"],
        ),
    )

    monkeypatch.setattr(
        research_memory_tasks,
        "ResearchResultRepository",
        lambda session: repository,
    )

    with pytest.raises(
        TypeError,
        match="must be a dictionary",
    ):
        research_memory_tasks.index_research_memory_task.run(
            str(environment.task_id)
        )

    assert environment.db.rollback_called is True
    assert environment.db.closed is True

    assert FakeResearchMemoryIndexingService.instances == []


def test_memory_worker_rolls_back_when_indexing_fails(
    monkeypatch,
    memory_worker_environment,
):
    environment = memory_worker_environment

    class FailingMemoryIndexingService:
        def __init__(self, db):
            self.db = db

        def index_research_memory(
            self,
            project_id,
            task_id,
            research_result,
            task_topic,
        ):
            raise RuntimeError(
                "Simulated memory indexing failure."
            )

    monkeypatch.setattr(
        research_memory_tasks,
        "ResearchMemoryIndexingService",
        FailingMemoryIndexingService,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated memory indexing failure",
    ):
        research_memory_tasks.index_research_memory_task.run(
            str(environment.task_id)
        )

    assert environment.db.rollback_called is True
    assert environment.db.closed is True
