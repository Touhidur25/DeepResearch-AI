
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, update

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.research_library_item import ResearchLibraryItem
from app.models.research_project import ResearchProject
from app.models.research_task import ResearchTask
from app.models.research_update_item import ResearchUpdateItem
from app.models.research_update_monitor import ResearchUpdateMonitor
from app.models.user import User
from app.workers.research_update_tasks import (
    dispatch_due_research_update_monitors,
)


def main() -> None:
    if not settings.TAVILY_API_KEY:
        raise RuntimeError(
            "TAVILY_API_KEY is not configured. Check root .env."
        )

    print("PASS: Tavily API key is configured")

    user_id = uuid.uuid4()
    project_id = uuid.uuid4()
    task_id = uuid.uuid4()
    library_item_id = uuid.uuid4()

    db = SessionLocal()

    try:
        # --------------------------------------------------
        # 1. Create temporary research data
        # --------------------------------------------------

        user = User(
            id=user_id,
            email=f"research-updates-runtime-{user_id}@example.test",
            full_name="Research Updates Runtime Test",
            hashed_password="not-a-real-password-hash",
            is_active=True,
            is_verified=True,
        )

        db.add(user)
        db.flush()

        project = ResearchProject(
            id=project_id,
            user_id=user_id,
            title="Research Updates Runtime Test",
            description="Temporary Celery and Tavily verification.",
            status="active",
        )

        db.add(project)
        db.flush()

        task = ResearchTask(
            id=task_id,
            project_id=project_id,
            topic="Recent developments in artificial intelligence research",
            depth="intermediate",
            mode="deep",
            output_language="english",
            max_sources=10,
            additional_instructions="Runtime integration verification.",
            status="completed",
            progress=100,
        )

        db.add(task)
        db.flush()

        library_item = ResearchLibraryItem(
            id=library_item_id,
            user_id=user_id,
            task_id=task_id,
        )

        db.add(library_item)
        db.flush()

        monitor = ResearchUpdateMonitor(
            library_item_id=library_item_id,
            interval_hours=24,
            is_active=True,
            next_check_at=datetime.now(timezone.utc)
            - timedelta(minutes=2),
        )

        db.add(monitor)
        db.commit()

        monitor_id = monitor.id

        print("PASS: Temporary due monitor created")

        # --------------------------------------------------
        # 2. Trigger actual Celery dispatcher
        # --------------------------------------------------

        dispatcher_result = (
            dispatch_due_research_update_monitors.delay()
        )

        dispatch_data = dispatcher_result.get(
            timeout=30,
            propagate=True,
        )

        print(f"Dispatcher result: {dispatch_data}")

        assert dispatch_data["status"] == "completed"
        assert dispatch_data["dispatched"] >= 1

        print("PASS: Dispatcher submitted monitor task to Redis")

        # --------------------------------------------------
        # 3. Wait for actual Worker and Tavily execution
        # --------------------------------------------------

        deadline = time.monotonic() + 150
        completed = False

        while time.monotonic() < deadline:
            db.expire_all()

            current_monitor = db.get(
                ResearchUpdateMonitor,
                monitor_id,
            )

            if (
                current_monitor is not None
                and current_monitor.last_checked_at is not None
            ):
                completed = True
                break

            time.sleep(2)

        if not completed:
            raise TimeoutError(
                "Monitor check did not complete within 150 seconds. "
                "Inspect the Celery Worker terminal for errors."
            )

        print("PASS: Celery Worker completed monitor check")

        # --------------------------------------------------
        # 4. Verify persisted check timestamps
        # --------------------------------------------------

        db.refresh(current_monitor)

        assert current_monitor.last_checked_at is not None
        assert current_monitor.next_check_at is not None

        print("PASS: Last checked timestamp persisted")
        print("PASS: Next check timestamp persisted")

        # --------------------------------------------------
        # 5. Verify persisted Tavily results
        # --------------------------------------------------

        update_count = db.scalar(
            select_count_statement(monitor_id)
        )

        print(f"Persisted Tavily updates: {update_count}")

        print(
            "\nALL RESEARCH UPDATE RUNTIME "
            "CHECKS PASSED"
        )

    finally:
        db.rollback()
        db.close()

        # --------------------------------------------------
        # 6. Cleanup temporary records
        # --------------------------------------------------

        cleanup_db = SessionLocal()

        try:
            cleanup_db.execute(
                delete(ResearchUpdateItem).where(
                    ResearchUpdateItem.monitor_id.in_(
                        cleanup_db.query(
                            ResearchUpdateMonitor.id
                        ).filter(
                            ResearchUpdateMonitor.library_item_id
                            == library_item_id
                        )
                    )
                )
            )

            cleanup_db.execute(
                delete(ResearchUpdateMonitor).where(
                    ResearchUpdateMonitor.library_item_id
                    == library_item_id
                )
            )

            cleanup_db.execute(
                delete(ResearchLibraryItem).where(
                    ResearchLibraryItem.id == library_item_id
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
                delete(User).where(User.id == user_id)
            )

            cleanup_db.commit()
            print("PASS: Temporary runtime data cleaned up")

        except Exception:
            cleanup_db.rollback()
            raise

        finally:
            cleanup_db.close()


def select_count_statement(monitor_id):
    return (
        func.count(ResearchUpdateItem.id)
        .select()
        .where(ResearchUpdateItem.monitor_id == monitor_id)
    )


if __name__ == "__main__":
    main()
