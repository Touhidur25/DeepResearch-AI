
import uuid
from types import SimpleNamespace

import pytest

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
        )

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

    assert environment.service.progress_updates[-1]["progress"] == 99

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
