from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import initialize_database
from app.errors import register_exception_handlers
from app.routers.auth import router as auth_router
from app.routers.catalogue import router as catalogue_router
from app.routers.drafting import router as drafting_router
from app.routers.events import router as events_router
from app.routers.features import router as features_router
from app.routers.feedback import router as feedback_router
from app.routers.health import router as health_router
from app.routers.insights import router as insights_router
from app.routers.moderation import router as moderation_router
from app.routers.profiles import router as profiles_router
from app.routers.projects import router as projects_router
from app.routers.resources import router as resources_router
from app.routers.revisions import router as revisions_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    initialize_database()
    yield


def create_app() -> FastAPI:
    application = FastAPI(title="ANVAY API", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(application)
    application.include_router(auth_router, prefix="/api")
    application.include_router(catalogue_router, prefix="/api")
    application.include_router(drafting_router, prefix="/api")
    application.include_router(events_router, prefix="/api")
    application.include_router(feedback_router, prefix="/api")
    application.include_router(health_router, prefix="/api")
    application.include_router(insights_router, prefix="/api")
    application.include_router(moderation_router, prefix="/api")
    application.include_router(features_router, prefix="/api")
    application.include_router(profiles_router, prefix="/api")
    application.include_router(projects_router, prefix="/api")
    application.include_router(resources_router, prefix="/api")
    application.include_router(revisions_router, prefix="/api")
    return application


app = create_app()
