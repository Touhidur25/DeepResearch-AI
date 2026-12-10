
import uuid
from datetime import datetime, timedelta, timezone

from celery.exceptions import MaxRetriesExceededError
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.session import SessionLocal
from app.integrations.tavily import search_tavily
from app.models.research_library_item import ResearchLibraryItem
from app.models.research_project import ResearchProject
from app.models.research_task import ResearchTask
from app.models.research_update_item import ResearchUpdateItem
from app.models.research_update_monitor import ResearchUpdateMonitor
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    name="workers.check_research_update_monitor",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def check_research_update_monitor(
    self,
    monitor_id: str,
) -> dict:
    """
    Search Tavily for new sources related to a saved research topic.
    Duplicate URLs are ignored by the database unique constraint.
    """
    db = SessionLocal()

    try:
        parsed_monitor_id = uuid.UUID(monitor_id)

        row = db.execute(
            select(
                ResearchUpdateMonitor,
                ResearchLibraryItem,
                ResearchTask,
                ResearchProject,
            )
            .join(
                ResearchLibraryItem,
                ResearchUpdateMonitor.library_item_id
                == ResearchLibraryItem.id,
            )
            .join(
                ResearchTask,
                ResearchLibraryItem.task_id == ResearchTask.id,
            )
            .join(
                ResearchProject,
                ResearchTask.project_id == ResearchProject.id,
            )
            .where(
                ResearchUpdateMonitor.id == parsed_monitor_id,
                ResearchUpdateMonitor.is_active.is_(True),
            )
        ).one_or_none()

        if row is None:
            return {
                "monitor_id": monitor_id,
                "status": "skipped",
                "reason": "Monitor not found or inactive.",
            }

        monitor, library_item, task, project = row

        query = f"{task.topic} latest developments new research"

        results = search_tavily(
            query=query,
            max_results=10,
            search_depth="basic",
        )

        now = datetime.now(timezone.utc)
        inserted_count = 0

        for result in results:
            url = result.get("url")
            title = result.get("title")

            if not url or not title:
                continue

            statement = (
                pg_insert(ResearchUpdateItem)
                .values(
                    id=uuid.uuid4(),
                    monitor_id=monitor.id,
                    title=str(title)[:1000],
                    url=str(url),
                    content=result.get("content"),
                    score=result.get("score"),
                    published_date=result.get("published_date"),
                    is_read=False,
                    detected_at=now,
                )
                .on_conflict_do_nothing(
                    index_elements=[
                        "monitor_id",
                        "url",
                    ]
                )
            )

            inserted = db.execute(statement)
            inserted_count += inserted.rowcount or 0

        monitor.last_checked_at = now
        monitor.next_check_at = now + timedelta(
            hours=monitor.interval_hours
        )

        db.commit()

        return {
            "monitor_id": monitor_id,
            "status": "completed",
            "results_found": len(results),
            "new_updates": inserted_count,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


@celery_app.task(
    name="workers.dispatch_due_research_update_monitors",
)
def dispatch_due_research_update_monitors() -> dict:
    """
    Find due monitors and enqueue individual monitoring tasks.
    """
    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)

        monitors = db.scalars(
            select(ResearchUpdateMonitor)
            .where(
                ResearchUpdateMonitor.is_active.is_(True),
                ResearchUpdateMonitor.next_check_at <= now,
            )
            .order_by(
                ResearchUpdateMonitor.next_check_at.asc()
            )
            .limit(100)
            .with_for_update(skip_locked=True)
        ).all()

        dispatched_ids = []

        for monitor in monitors:
            monitor.next_check_at = now + timedelta(
                hours=monitor.interval_hours
            )
            dispatched_ids.append(str(monitor.id))

        db.commit()

        dispatched_count = 0

        for monitor_id in dispatched_ids:
            check_research_update_monitor.delay(monitor_id)
            dispatched_count += 1

        return {
            "status": "completed",
            "dispatched": dispatched_count,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
