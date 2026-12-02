
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.services.health_service import check_database, check_redis


router = APIRouter()


@router.get("/health", tags=["Health"])
def health_check():
    database_status = check_database()
    redis_status = check_redis()

    is_healthy = (
        database_status["status"] == "healthy"
        and redis_status["status"] == "healthy"
    )

    response = {
        "status": "healthy" if is_healthy else "unhealthy",
        "service": "DeepResearch AI Backend",
        "dependencies": {
            "database": database_status,
            "redis": redis_status,
        },
    }

    return JSONResponse(
        status_code=200 if is_healthy else 503,
        content=response,
    )
