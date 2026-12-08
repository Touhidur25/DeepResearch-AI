from app.workers.celery_app import celery_app


@celery_app.task(name="workers.health_check")
def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "message": "Celery worker is running successfully.",
    }