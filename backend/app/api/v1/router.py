from fastapi import APIRouter

from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.knowledge_graph import (
    router as knowledge_graph_router,
)
from app.api.v1.routes.research_debates import (
    router as research_debates_router,
)
from app.api.v1.routes.research_projects import (
    router as research_projects_router,
)
from app.api.v1.routes.research_rag import (
    router as research_rag_router,
)
from app.api.v1.routes.research_tasks import (
    router as research_tasks_router,
)
from app.api.v1.routes.research_task_events import (
    router as research_task_events_router,
)
from app.api.v1.routes.research_task_lifecycle import (
    router as research_task_lifecycle_router,
)
from app.api.v1.routes.users import router as users_router


api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(research_projects_router)
api_router.include_router(research_tasks_router)
api_router.include_router(research_task_events_router)
api_router.include_router(research_task_lifecycle_router)
api_router.include_router(knowledge_graph_router)
api_router.include_router(research_debates_router)
api_router.include_router(research_rag_router)