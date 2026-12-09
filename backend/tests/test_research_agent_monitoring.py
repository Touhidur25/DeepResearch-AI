
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.graphs import agent_monitoring
from app.models.research_agent_run import ResearchAgentRun
from app.services.research_agent_monitoring_service import (
    ResearchAgentMonitoringService,
)


def create_session_factory():
    session = MagicMock()
    run_id = uuid4()

    def add_side_effect(obj):
        if isinstance(obj, ResearchAgentRun) and obj.id is None:
            obj.id = run_id

    session.add.side_effect = add_side_effect

    return session, MagicMock(return_value=session), run_id


def test_start_run_persists_agent_run_and_started_event():
    session, factory, run_id = create_session_factory()
    service = ResearchAgentMonitoringService(factory)
    task_id = uuid4()

    result = service.start_run(
        task_id=task_id,
        agent_name="plan_research",
        agent_role="Research Planner",
        execution_type="agent",
        current_activity="Create research plan",
        input_state={
            "topic": "AI research",
            "depth": "deep",
            "sources": [{"content": "large source"}],
        },
    )

    assert result == run_id
    assert session.flush.called
    assert session.commit.called

    added_objects = [
        call.args[0]
        for call in session.add.call_args_list
    ]

    run = next(
        obj for obj in added_objects
        if isinstance(obj, ResearchAgentRun)
    )

    event = next(
        obj for obj in added_objects
        if obj.__class__.__name__ == "ResearchTaskEvent"
    )

    assert run.task_id == task_id
    assert run.agent_name == "plan_research"
    assert run.status == "running"
    assert "AI research" in run.input_summary
    assert "large source" not in run.input_summary

    assert event.event_type == "agent_started"
    assert event.status == "running"
    assert event.event_data["agent_run_id"] == str(run_id)

    session.close.assert_called_once()


def test_start_run_monitoring_failure_does_not_raise():
    session, factory, _ = create_session_factory()
    session.commit.side_effect = RuntimeError("Database unavailable")

    service = ResearchAgentMonitoringService(factory)

    result = service.start_run(
        task_id=uuid4(),
        agent_name="plan_research",
        agent_role="Research Planner",
        execution_type="agent",
        current_activity="Create research plan",
        input_state={"topic": "AI"},
    )

    assert result is None
    session.rollback.assert_called_once()
    session.close.assert_called_once()


def test_complete_run_persists_completion_and_event():
    session, factory, run_id = create_session_factory()
    task_id = uuid4()

    run = MagicMock(spec=ResearchAgentRun)
    run.id = run_id
    run.task_id = task_id

    session.query.return_value.filter.return_value.first.return_value = run

    service = ResearchAgentMonitoringService(factory)

    service.complete_run(
        run_id=run_id,
        task_id=task_id,
        agent_name="plan_research",
        agent_role="Research Planner",
        output={
            "summary": "Plan completed",
            "usage_metadata": {
                "input_tokens": 100,
                "output_tokens": 50,
                "total_tokens": 150,
            },
        },
        duration_ms=1250,
    )

    assert run.status == "completed"
    assert run.current_activity == "Completed"
    assert run.duration_ms == 1250
    assert run.prompt_tokens == 100
    assert run.completion_tokens == 50
    assert run.total_tokens == 150
    assert run.completed_at is not None

    added_events = [
        call.args[0]
        for call in session.add.call_args_list
        if call.args[0].__class__.__name__ == "ResearchTaskEvent"
    ]

    assert len(added_events) == 1
    assert added_events[0].event_type == "agent_completed"
    assert added_events[0].status == "completed"
    assert session.commit.called


def test_complete_run_keeps_token_usage_null_when_unavailable():
    session, factory, run_id = create_session_factory()
    task_id = uuid4()

    run = MagicMock(spec=ResearchAgentRun)
    run.id = run_id
    run.task_id = task_id

    session.query.return_value.filter.return_value.first.return_value = run

    service = ResearchAgentMonitoringService(factory)

    service.complete_run(
        run_id=run_id,
        task_id=task_id,
        agent_name="search_web_sources",
        agent_role="Web Search",
        output={"sources_count": 4},
        duration_ms=500,
    )

    assert run.prompt_tokens is None
    assert run.completion_tokens is None
    assert run.total_tokens is None


def test_fail_run_persists_failure_and_event():
    session, factory, run_id = create_session_factory()
    task_id = uuid4()

    run = MagicMock(spec=ResearchAgentRun)
    run.id = run_id
    run.task_id = task_id

    session.query.return_value.filter.return_value.first.return_value = run

    service = ResearchAgentMonitoringService(factory)

    error = ValueError("Invalid research response")

    service.fail_run(
        run_id=run_id,
        task_id=task_id,
        agent_name="plan_research",
        agent_role="Research Planner",
        error=error,
        duration_ms=750,
    )

    assert run.status == "failed"
    assert run.error_type == "ValueError"
    assert run.error_message == "Invalid research response"
    assert run.duration_ms == 750
    assert run.completed_at is not None

    added_events = [
        call.args[0]
        for call in session.add.call_args_list
        if call.args[0].__class__.__name__ == "ResearchTaskEvent"
    ]

    assert len(added_events) == 1
    assert added_events[0].event_type == "agent_failed"
    assert added_events[0].status == "failed"
    assert session.commit.called


def test_lifecycle_operations_ignore_missing_run_id():
    service = ResearchAgentMonitoringService(
        MagicMock()
    )

    service.complete_run(
        run_id=None,
        task_id=uuid4(),
        agent_name="plan_research",
        agent_role="Research Planner",
        output={},
        duration_ms=0,
    )

    service.fail_run(
        run_id=None,
        task_id=uuid4(),
        agent_name="plan_research",
        agent_role="Research Planner",
        error=RuntimeError("Test"),
        duration_ms=0,
    )


def test_node_wrapper_executes_original_node_when_task_id_missing():
    original_node = MagicMock(return_value={"result": "ok"})

    monitored = agent_monitoring.instrument_research_node(
        "plan_research",
        original_node,
    )

    state = {"topic": "AI research"}

    result = monitored(state)

    assert result == {"result": "ok"}
    original_node.assert_called_once_with(state)


def test_node_wrapper_records_successful_execution(monkeypatch):
    monitor = MagicMock()
    monitor.start_run.return_value = uuid4()

    monkeypatch.setattr(agent_monitoring, "_MONITOR", monitor)

    original_node = MagicMock(
        return_value={"summary": "Research plan completed"}
    )

    monitored = agent_monitoring.instrument_research_node(
        "plan_research",
        original_node,
    )

    task_id = uuid4()
    result = monitored({
        "task_id": task_id,
        "topic": "AI research",
    })

    assert result == {"summary": "Research plan completed"}
    monitor.start_run.assert_called_once()
    monitor.complete_run.assert_called_once()
    monitor.fail_run.assert_not_called()


def test_node_wrapper_records_failure_and_reraises(monkeypatch):
    monitor = MagicMock()
    monitor.start_run.return_value = uuid4()

    monkeypatch.setattr(agent_monitoring, "_MONITOR", monitor)

    error = RuntimeError("Agent execution failed")

    def failing_node(state):
        raise error

    monitored = agent_monitoring.instrument_research_node(
        "plan_research",
        failing_node,
    )

    with pytest.raises(RuntimeError, match="Agent execution failed"):
        monitored({"task_id": uuid4(), "topic": "AI"})

    monitor.fail_run.assert_called_once()
    monitor.complete_run.assert_not_called()


def test_node_wrapper_continues_when_monitoring_start_fails(monkeypatch):
    monitor = MagicMock()
    monitor.start_run.return_value = None

    monkeypatch.setattr(agent_monitoring, "_MONITOR", monitor)

    original_node = MagicMock(return_value={"result": "ok"})

    monitored = agent_monitoring.instrument_research_node(
        "plan_research",
        original_node,
    )

    result = monitored({
        "task_id": uuid4(),
        "topic": "AI research",
    })

    assert result == {"result": "ok"}
    original_node.assert_called_once()
    monitor.complete_run.assert_called_once()
