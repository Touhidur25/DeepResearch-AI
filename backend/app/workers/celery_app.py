
from celery import Celery
from celery.schedules import crontab

from app.core.config import settings


celery_app = Celery(
    "deepresearch_ai",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.health_tasks",
        "app.workers.research_tasks",
        "app.workers.research_indexing_tasks",
        "app.workers.research_memory_tasks",
        "app.workers.research_update_tasks",
    ],
)


celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "dispatch-due-research-update-monitors": {
            "task": "workers.dispatch_due_research_update_monitors",
            "schedule": 60.0,
        },
    },
)
