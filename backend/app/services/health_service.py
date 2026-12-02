
import logging

import redis
from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine


logger = logging.getLogger(__name__)


def check_database() -> dict:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception:
        logger.exception("Database health check failed")

        return {
            "status": "unhealthy",
            "database": "disconnected",
        }


def check_redis() -> dict:
    client = None

    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=3,
            socket_timeout=3,
            decode_responses=True,
        )

        client.ping()

        return {
            "status": "healthy",
            "redis": "connected",
        }

    except Exception:
        logger.exception("Redis health check failed")

        return {
            "status": "unhealthy",
            "redis": "disconnected",
        }

    finally:
        if client is not None:
            client.close()
