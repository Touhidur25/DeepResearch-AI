
import uuid

from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models.research_agent_run import ResearchAgentRun
from app.models.research_project import ResearchProject
from app.models.research_task import ResearchTask
from app.models.research_task_event import ResearchTaskEvent
from app.models.user import User
from app.services.research_agent_monitoring_service import (
    ResearchAgentMonitoringService,
)


def main() -> None:
    user_id = uuid.uuid4()
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()

    email = f"agent-monitor-e2e-{user_id}@example.test"

    db = SessionLocal()
    monitoring = ResearchAgentMonitoringService(
        session_factory=SessionLocal
    )

    try:
        # --------------------------------------------------
        # 1. Create temporary database records
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=email,
            full_name="Agent Monitoring E2E Test",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add(user)
        db.flush()

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Temporary Agent Monitoring Project",
            description="Agent monitoring database verification.",
            status="active",
        )

        db.add(project)
        db.flush()

        task = ResearchTask(
            id=task_id,
            project_id=project_id,
            topic="Agent Monitoring Integration Verification",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=5,
            status="completed",
            progress=100,
        )

        db.add(task)
        db.commit()

        print("PASS: Temporary user created")
        print("PASS: Temporary project created")
        print("PASS: Temporary research task created")

        # --------------------------------------------------
        # 2. Verify successful agent execution
        # --------------------------------------------------

        print("\nStarting successful agent execution...")

        completed_run_id = monitoring.start_run(
            task_id=task_id,
            agent_name="plan_research",
            agent_role="research_planner",
            execution_type="llm",
            current_activity="Creating research plan",
            input_state={
                "topic": "Agent Monitoring Integration Verification",
                "depth": "intermediate",
                "task_id": str(task_id),
                "project_id": str(project_id),
            },
        )

        assert completed_run_id is not None, (
            "Failed to persist the agent start event."
        )

        print("PASS: Agent start persisted")

        monitoring.complete_run(
            run_id=completed_run_id,
            task_id=task_id,
            agent_name="plan_research",
            agent_role="research_planner",
            output={
                "research_questions": [
                    "How does agent monitoring work?",
                    "How are lifecycle events persisted?",
                ],
                "stage": "planning_completed",
            },
            duration_ms=1250,
        )

        print("PASS: Agent completion persisted")

        # --------------------------------------------------
        # 3. Verify failed agent execution
        # --------------------------------------------------

        print("\nStarting failed agent execution...")

        failed_run_id = monitoring.start_run(
            task_id=task_id,
            agent_name="search_web_sources",
            agent_role="web_search_agent",
            execution_type="tool",
            current_activity="Searching research sources",
            input_state={
                "topic": "Agent Monitoring Integration Verification",
                "task_id": str(task_id),
                "project_id": str(project_id),
            },
        )

        assert failed_run_id is not None, (
            "Failed to persist the second agent start event."
        )

        print("PASS: Second agent start persisted")

        monitoring.fail_run(
            run_id=failed_run_id,
            task_id=task_id,
            agent_name="search_web_sources",
            agent_role="web_search_agent",
            error=RuntimeError(
                "Simulated agent failure for integration testing."
            ),
            duration_ms=450,
        )

        print("PASS: Agent failure persisted")

        # --------------------------------------------------
        # 4. Verify actual PostgreSQL agent run records
        # --------------------------------------------------

        db.expire_all()

        completed_run = db.execute(
            select(ResearchAgentRun).where(
                ResearchAgentRun.id == completed_run_id,
                ResearchAgentRun.task_id == task_id,
            )
        ).scalar_one_or_none()

        failed_run = db.execute(
            select(ResearchAgentRun).where(
                ResearchAgentRun.id == failed_run_id,
                ResearchAgentRun.task_id == task_id,
            )
        ).scalar_one_or_none()

        assert completed_run is not None
        assert failed_run is not None

        assert completed_run.status == "completed"
        assert completed_run.duration_ms == 1250
        assert completed_run.completed_at is not None
        assert completed_run.output_summary

        assert failed_run.status == "failed"
        assert failed_run.duration_ms == 450
        assert failed_run.completed_at is not None
        assert failed_run.error_type == "RuntimeError"
        assert "Simulated agent failure" in failed_run.error_message

        assert completed_run.prompt_tokens is None
        assert completed_run.completion_tokens is None
        assert completed_run.total_tokens is None

        assert completed_run.input_summary
        assert failed_run.input_summary

        print("PASS: Completed agent run exists in PostgreSQL")
        print("PASS: Failed agent run exists in PostgreSQL")
        print("PASS: Input and output summaries persisted")
        print("PASS: Execution status and duration persisted")
        print("PASS: Error type and message persisted")
        print("PASS: Unavailable token usage remains NULL")

        # --------------------------------------------------
        # 5. Verify actual Feature28 event table records
        # --------------------------------------------------

        events = db.execute(
            select(ResearchTaskEvent)
            .where(ResearchTaskEvent.task_id == task_id)
            .order_by(ResearchTaskEvent.created_at.asc())
        ).scalars().all()

        assert len(events) == 4, (
            f"Expected 4 agent lifecycle events, got {len(events)}."
        )

        expected_event_types = [
            "agent_started",
            "agent_completed",
            "agent_started",
            "agent_failed",
        ]

        actual_event_types = [
            event.event_type
            for event in events
        ]

        assert actual_event_types == expected_event_types, (
            f"Unexpected event sequence: {actual_event_types}"
        )

        completed_event = events[1]
        failed_event = events[3]

        assert str(
            completed_run_id
        ) == completed_event.event_data["agent_run_id"]

        assert str(
            failed_run_id
        ) == failed_event.event_data["agent_run_id"]

        assert completed_event.status == "completed"
        assert failed_event.status == "failed"

        assert completed_event.event_data["agent_name"] == (
            "plan_research"
        )

        assert failed_event.event_data["agent_name"] == (
            "search_web_sources"
        )

        assert failed_event.event_data["error_type"] == (
            "RuntimeError"
        )

        print("PASS: agent_started events persisted")
        print("PASS: agent_completed event persisted")
        print("PASS: agent_failed event persisted")
        print("PASS: Event order preserved for this execution")
        print("PASS: Events reference correct agent run IDs")

        # --------------------------------------------------
        # 6. Verify task isolation
        # --------------------------------------------------

        other_task_id = uuid.uuid4()

        unrelated_runs = db.execute(
            select(ResearchAgentRun).where(
                ResearchAgentRun.task_id == other_task_id
            )
        ).scalars().all()

        unrelated_events = db.execute(
            select(ResearchTaskEvent).where(
                ResearchTaskEvent.task_id == other_task_id
            )
        ).scalars().all()

        assert unrelated_runs == []
        assert unrelated_events == []

        print("PASS: Agent records remain task-scoped")

        print(
            "\nALL AGENT MONITORING DATABASE "
            "INTEGRATION CHECKS PASSED"
        )

    finally:
        db.rollback()
        db.close()

        # --------------------------------------------------
        # 7. Cleanup only temporary integration test records
        # --------------------------------------------------

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchTaskEvent).where(
                    ResearchTaskEvent.task_id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchAgentRun).where(
                    ResearchAgentRun.task_id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchTask).where(
                    ResearchTask.id == task_id
                )
            )

            cleanup_db.execute(
                delete(ResearchProject).where(
                    ResearchProject.id == project_id
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.id == user_id
                )
            )

            cleanup_db.commit()

            print(
                "PASS: Temporary agent monitoring data cleaned up"
            )

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()


if __name__ == "__main__":
    main()
