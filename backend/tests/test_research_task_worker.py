
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.models.research_task import ResearchTask
from app.models.research_task_event import ResearchTaskEvent
from app.services import research_task_worker_service
from app.services.research_task_worker_service import (
    ResearchTaskWorkerService,
)
from app.workers import research_tasks


class FakeDatabase:
    def __init__(self):
        self.closed = False
        self.rollback_called = False

    def get(self, model, task_id):
        return SimpleNamespace(
            id=task_id,
            project_id=uuid.uuid4(),
            topic="Artificial Intelligence",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=10,
            additional_instructions=None,
            custom_urls=[],
        )

    def scalar(self, statement):
        # These worker tests execute normal research tasks.
        # Normal tasks do not have a follow-up relationship.
        return None

    def rollback(self):
        self.rollback_called = True

    def close(self):
        self.closed = True


class FakeWorkerService:
    def __init__(self, db):
        self.db = db
        self.cancelled = False
        self.progress_updates = []
        self.completed = False
        self.failed = False

    def start_task(self, task_id):
        return True

    def is_cancelled(self, task_id):
        return self.cancelled

    def update_progress(
        self,
        task_id,
        progress,
        message,
        event_data=None,
    ):
        self.progress_updates.append(
            {
                "progress": progress,
                "message": message,
                "event_data": event_data,
            }
        )
        return True

    def complete_task(self, task_id, message):
        self.completed = True
        return True

    def fail_task(
        self,
        task_id,
        message,
        event_data=None,
    ):
        self.failed = True
        self.failure_message = message
        self.failure_event_data = event_data
        return True


class FakeResearchResultRepository:
    instances = []

    def __init__(self, db):
        self.db = db
        self.saved_task_id = None
        self.saved_result = None
        self.__class__.instances.append(self)

    def create_or_update(self, task_id, result):
        self.saved_task_id = task_id
        self.saved_result = result


class FakeKnowledgeGraphPersistenceService:
    instances = []

    def __init__(self, db):
        self.db = db
        self.persist_arguments = None
        self.__class__.instances.append(self)

    def persist(
        self,
        task_id,
        knowledge_entities,
        knowledge_relationships,
        source_summaries,
        commit=True,
    ):
        self.persist_arguments = {
            "task_id": task_id,
            "knowledge_entities": knowledge_entities,
            "knowledge_relationships": knowledge_relationships,
            "source_summaries": source_summaries,
            "commit": commit,
        }

        return {
            "knowledge_entity_count": len(knowledge_entities),
            "knowledge_relationship_count": len(
                knowledge_relationships
            ),
            "knowledge_entity_evidence_count": 0,
            "knowledge_relationship_evidence_count": 0,
            "knowledge_evidence_count": 0,
        }


class FakeResearchMemoryRetrievalService:
    instances = []
    memories = []
    error = None

    def __init__(self, db):
        self.db = db
        self.__class__.instances.append(self)

    def retrieve_project_memories(
        self,
        project_id,
        topic,
        limit=8,
    ):
        self.project_id = project_id
        self.topic = topic
        self.limit = limit

        if self.error is not None:
            raise self.error

        return self.memories


class FakeResearchGraph:
    def __init__(self, states=None, error=None):
        self.states = states or []
        self.error = error
        self.received_input = None
        self.received_stream_mode = None

    def stream(self, initial_state, stream_mode):
        self.received_input = initial_state
        self.received_stream_mode = stream_mode

        if self.error is not None:
            raise self.error

        yield from self.states


class FakeEventRepository:
    def __init__(self, db):
        self.db = db
        self.events = []

    def add(
        self,
        task_id,
        event_type,
        status,
        message,
        progress,
        event_data=None,
    ):
        event = SimpleNamespace(
            task_id=task_id,
            event_type=event_type,
            status=status,
            message=message,
            progress=progress,
            event_data=event_data,
        )

        self.events.append(event)

        return event


class FakeWorkerDatabase:
    def __init__(self, task, latest_event=None):
        self.task = task
        self.latest_event = latest_event
        self.committed = False
        self.rollback_called = False
        self.scalar_calls = 0

    def scalar(self, statement):
        entity = statement.column_descriptions[0]["entity"]

        if entity is ResearchTask:
            return self.task

        if entity is ResearchTaskEvent:
            return self.latest_event

        raise AssertionError(
            f"Unexpected query entity: {entity}"
        )

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rollback_called = True


@pytest.fixture
def worker_environment(monkeypatch):
    task_id = uuid.uuid4()

    db = FakeDatabase()
    service = FakeWorkerService(db)

    FakeResearchResultRepository.instances = []
    FakeKnowledgeGraphPersistenceService.instances = []
    FakeResearchMemoryRetrievalService.instances = []
    FakeResearchMemoryRetrievalService.memories = []
    FakeResearchMemoryRetrievalService.error = None

    monkeypatch.setattr(
        research_tasks,
        "SessionLocal",
        lambda: db,
    )

    monkeypatch.setattr(
        research_tasks,
        "ResearchTaskWorkerService",
        lambda session: service,
    )

    monkeypatch.setattr(
        research_tasks,
        "ResearchResultRepository",
        FakeResearchResultRepository,
    )

    monkeypatch.setattr(
        research_tasks,
        "KnowledgeGraphPersistenceService",
        FakeKnowledgeGraphPersistenceService,
    )

    monkeypatch.setattr(
        research_tasks,
        "ResearchMemoryRetrievalService",
        FakeResearchMemoryRetrievalService,
    )

    monkeypatch.setattr(
        research_tasks.index_research_result_task,
        "delay",
        lambda task_id: SimpleNamespace(
            id="fake-rag-indexing-task-id"
        ),
    )

    monkeypatch.setattr(
        research_tasks.index_research_memory_task,
        "delay",
        lambda task_id: SimpleNamespace(
            id="fake-memory-indexing-task-id"
        ),
    )

    return SimpleNamespace(
        task_id=task_id,
        db=db,
        service=service,
    )


@pytest.fixture
def worker_service_environment(monkeypatch):
    task = SimpleNamespace(
        id=uuid.uuid4(),
        status="running",
        progress=50,
    )

    latest_event = SimpleNamespace(
        task_id=task.id,
        event_type="progress_updated",
        progress=50,
        message="Source assessment completed.",
        event_data={
            "current_stage": "source_assessment_completed",
            "graph_progress": 50,
        },
    )

    db = FakeWorkerDatabase(
        task=task,
        latest_event=latest_event,
    )

    event_repository = FakeEventRepository(db)

    monkeypatch.setattr(
        research_task_worker_service,
        "ResearchTaskEventRepository",
        lambda session: event_repository,
    )

    service = ResearchTaskWorkerService(db)

    return SimpleNamespace(
        task=task,
        latest_event=latest_event,
        db=db,
        event_repository=event_repository,
        service=service,
    )


def test_worker_executes_graph_and_persists_results(
    monkeypatch,
    worker_environment,
):
    environment = worker_environment

    memory_context = [
        {
            "memory_id": str(uuid.uuid4()),
            "memory_type": "finding",
            "content": "Previous verified AI research finding.",
            "confidence": 0.95,
            "similarity": 0.82,
            "source_references": [],
            "source_task_id": str(uuid.uuid4()),
        }
    ]

    FakeResearchMemoryRetrievalService.memories = memory_context

    graph_state = {
        "task_id": str(environment.task_id),
        "topic": "Artificial Intelligence",
        "progress": 100,
        "current_stage": "knowledge_graph_extraction_completed",
        "findings": [
            {"claim": "AI is widely used in research."}
        ],
        "source_summaries": [
            {
                "source_id": "source-1",
                "title": "AI Research",
                "url": "https://example.com/ai",
            }
        ],
        "knowledge_entities": [
            {
                "canonical_name": "Artificial Intelligence",
                "entity_type": "concept",
            }
        ],
        "knowledge_relationships": [],
    }

    graph = FakeResearchGraph(states=[graph_state])

    monkeypatch.setattr(
        research_tasks,
        "research_graph",
        graph,
    )

    result = research_tasks.execute_research_task.run(
        str(environment.task_id)
    )

    assert result["status"] == "completed"

    assert graph.received_stream_mode == "values"

    assert graph.received_input["topic"] == (
        "Artificial Intelligence"
    )

    assert graph.received_input["depth"] == "intermediate"

    assert graph.received_input["project_memory_context"] == (
        memory_context
    )

    assert graph.received_input["project_memory_count"] == 1

    retrieval_service = (
        FakeResearchMemoryRetrievalService.instances[0]
    )

    assert retrieval_service.topic == "Artificial Intelligence"
    assert retrieval_service.limit == 8

    progress_update = environment.service.progress_updates[-1]

    assert progress_update["progress"] == 99

    assert progress_update["event_data"]["current_stage"] == (
        "knowledge_graph_extraction_completed"
    )

    assert progress_update["event_data"]["graph_progress"] == 100
    assert progress_update["event_data"]["stage_progress"] == 100

    assert (
        progress_update["event_data"]["source_counts"]["summarized"]
        == 1
    )

    assert (
        progress_update["event_data"]["knowledge_graph_counts"][
            "entities"
        ]
        == 1
    )

    assert environment.service.completed is True
    assert environment.service.failed is False

    saved_result = FakeResearchResultRepository.instances[0]

    assert saved_result.saved_task_id == environment.task_id
    assert saved_result.saved_result["findings"] == (
        graph_state["findings"]
    )

    graph_persistence = (
        FakeKnowledgeGraphPersistenceService.instances[0]
    )

    assert graph_persistence.persist_arguments["commit"] is False

    assert (
        graph_persistence.persist_arguments["knowledge_entities"]
        == graph_state["knowledge_entities"]
    )

    assert result["knowledge_graph"]["knowledge_entity_count"] == 1

    assert result["rag_indexing"]["status"] == "queued"
    assert (
        result["rag_indexing"]["celery_task_id"]
        == "fake-rag-indexing-task-id"
    )

    assert result["memory_indexing"]["status"] == "queued"
    assert (
        result["memory_indexing"]["celery_task_id"]
        == "fake-memory-indexing-task-id"
    )

    assert result["project_memory_count"] == 1
    assert environment.db.closed is True


def test_worker_continues_without_memories_when_retrieval_fails(
    monkeypatch,
    worker_environment,
):
    environment = worker_environment

    FakeResearchMemoryRetrievalService.error = RuntimeError(
        "Simulated memory retrieval failure."
    )

    graph_state = {
        "task_id": str(environment.task_id),
        "topic": "Artificial Intelligence",
        "progress": 100,
        "current_stage": "gap_recommendations_completed",
        "source_summaries": [],
        "knowledge_entities": [],
        "knowledge_relationships": [],
    }

    graph = FakeResearchGraph(states=[graph_state])

    monkeypatch.setattr(
        research_tasks,
        "research_graph",
        graph,
    )

    result = research_tasks.execute_research_task.run(
        str(environment.task_id)
    )

    assert result["status"] == "completed"
    assert graph.received_input["project_memory_context"] == []
    assert graph.received_input["project_memory_count"] == 0
    assert result["project_memory_count"] == 0

    assert environment.service.completed is True
    assert environment.service.failed is False
    assert environment.db.closed is True


def test_worker_stops_when_task_is_cancelled(
    monkeypatch,
    worker_environment,
):
    environment = worker_environment
    environment.service.cancelled = True

    graph_state = {
        "progress": 25,
        "current_stage": "search_completed",
    }

    graph = FakeResearchGraph(states=[graph_state])

    monkeypatch.setattr(
        research_tasks,
        "research_graph",
        graph,
    )

    result = research_tasks.execute_research_task.run(
        str(environment.task_id)
    )

    assert result["status"] == "cancelled"

    assert environment.service.completed is False
    assert environment.service.failed is False

    assert FakeResearchResultRepository.instances == []
    assert FakeKnowledgeGraphPersistenceService.instances == []

    assert environment.db.closed is True


def test_worker_marks_task_failed_when_graph_raises(
    monkeypatch,
    worker_environment,
):
    environment = worker_environment

    graph = FakeResearchGraph(
        error=RuntimeError("Simulated graph failure.")
    )

    monkeypatch.setattr(
        research_tasks,
        "research_graph",
        graph,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated graph failure",
    ):
        research_tasks.execute_research_task.run(
            str(environment.task_id)
        )

    assert environment.db.rollback_called is True

    assert environment.service.failed is True
    assert environment.service.completed is False

    assert environment.db.closed is True


def test_rag_dispatch_failure_does_not_fail_completed_research(
    monkeypatch,
    worker_environment,
):
    environment = worker_environment

    graph_state = {
        "task_id": str(environment.task_id),
        "topic": "Artificial Intelligence",
        "progress": 100,
        "current_stage": "gap_recommendations_completed",
        "source_summaries": [],
        "knowledge_entities": [],
        "knowledge_relationships": [],
    }

    graph = FakeResearchGraph(states=[graph_state])

    monkeypatch.setattr(
        research_tasks,
        "research_graph",
        graph,
    )

    def fail_rag_dispatch(task_id):
        raise RuntimeError("Redis is unavailable.")

    monkeypatch.setattr(
        research_tasks.index_research_result_task,
        "delay",
        fail_rag_dispatch,
    )

    result = research_tasks.execute_research_task.run(
        str(environment.task_id)
    )

    assert result["status"] == "completed"

    assert result["rag_indexing"]["status"] == "dispatch_failed"
    assert result["memory_indexing"]["status"] == "queued"

    assert environment.service.completed is True
    assert environment.service.failed is False

    assert environment.db.rollback_called is False
    assert environment.db.closed is True


def test_memory_dispatch_failure_does_not_fail_completed_research(
    monkeypatch,
    worker_environment,
):
    environment = worker_environment

    graph_state = {
        "task_id": str(environment.task_id),
        "topic": "Artificial Intelligence",
        "progress": 100,
        "current_stage": "gap_recommendations_completed",
        "source_summaries": [],
        "knowledge_entities": [],
        "knowledge_relationships": [],
    }

    graph = FakeResearchGraph(states=[graph_state])

    monkeypatch.setattr(
        research_tasks,
        "research_graph",
        graph,
    )

    def fail_memory_dispatch(task_id):
        raise RuntimeError("Memory queue is unavailable.")

    monkeypatch.setattr(
        research_tasks.index_research_memory_task,
        "delay",
        fail_memory_dispatch,
    )

    result = research_tasks.execute_research_task.run(
        str(environment.task_id)
    )

    assert result["status"] == "completed"

    assert result["rag_indexing"]["status"] == "queued"
    assert result["memory_indexing"]["status"] == "dispatch_failed"

    assert environment.service.completed is True
    assert environment.service.failed is False

    assert environment.db.rollback_called is False
    assert environment.db.closed is True


def test_same_progress_with_changed_stage_creates_event(
    worker_service_environment,
):
    environment = worker_service_environment

    new_event_data = {
        "current_stage": "cross_source_analysis_completed",
        "graph_progress": 50,
        "stage_progress": 100,
    }

    result = environment.service.update_progress(
        task_id=environment.task.id,
        progress=50,
        message="Cross-source analysis completed.",
        event_data=new_event_data,
    )

    assert result is True
    assert environment.task.progress == 50

    assert len(environment.event_repository.events) == 1

    event = environment.event_repository.events[0]

    assert event.event_type == "progress_updated"
    assert event.progress == 50
    assert event.message == "Cross-source analysis completed."
    assert event.event_data == new_event_data

    assert environment.db.committed is True
    assert environment.db.rollback_called is False


def test_same_progress_with_identical_snapshot_skips_duplicate_event(
    worker_service_environment,
):
    environment = worker_service_environment

    result = environment.service.update_progress(
        task_id=environment.task.id,
        progress=50,
        message="Source assessment completed.",
        event_data={
            "current_stage": "source_assessment_completed",
            "graph_progress": 50,
        },
    )

    assert result is True
    assert environment.event_repository.events == []

    assert environment.db.committed is False
    assert environment.db.rollback_called is True


def test_same_progress_with_changed_source_counts_creates_event(
    worker_service_environment,
):
    environment = worker_service_environment

    new_event_data = {
        "current_stage": "source_assessment_completed",
        "graph_progress": 50,
        "stage_progress": 100,
        "source_counts": {
            "total": 10,
            "extracted": 10,
            "failed_extraction": 0,
            "assessed": 8,
            "summarized": 8,
        },
    }

    result = environment.service.update_progress(
        task_id=environment.task.id,
        progress=50,
        message="Source assessment completed.",
        event_data=new_event_data,
    )

    assert result is True
    assert len(environment.event_repository.events) == 1

    assert (
        environment.event_repository.events[0].event_data[
            "source_counts"
        ]["assessed"]
        == 8
    )

    assert environment.db.committed is True


def test_increased_progress_creates_event_without_duplicate_lookup(
    worker_service_environment,
):
    environment = worker_service_environment

    result = environment.service.update_progress(
        task_id=environment.task.id,
        progress=60,
        message="Fact verification completed.",
        event_data={
            "current_stage": "fact_verification_completed",
            "graph_progress": 60,
        },
    )

    assert result is True
    assert environment.task.progress == 60
    assert len(environment.event_repository.events) == 1

    event = environment.event_repository.events[0]

    assert event.progress == 60
    assert event.message == "Fact verification completed."
    assert environment.db.committed is True


def test_same_progress_without_metadata_preserves_existing_behavior(
    worker_service_environment,
):
    environment = worker_service_environment

    result = environment.service.update_progress(
        task_id=environment.task.id,
        progress=50,
        message="Another progress update.",
    )

    assert result is True
    assert environment.event_repository.events == []
    assert environment.db.rollback_called is True


def test_decreasing_progress_is_rejected(
    worker_service_environment,
):
    environment = worker_service_environment

    with pytest.raises(
        ValueError,
        match="Task progress cannot decrease",
    ):
        environment.service.update_progress(
            task_id=environment.task.id,
            progress=40,
            message="Invalid progress.",
            event_data={"current_stage": "invalid"},
        )

    assert environment.event_repository.events == []
    assert environment.db.rollback_called is True


def test_boolean_progress_is_rejected(
    worker_service_environment,
):
    environment = worker_service_environment

    with pytest.raises(
        ValueError,
        match="Progress must be an integer",
    ):
        environment.service.update_progress(
            task_id=environment.task.id,
            progress=True,
            message="Invalid progress.",
        )

    assert environment.event_repository.events == []

    # Validation happens before database transaction begins.
    assert environment.db.rollback_called is False
