from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.ask import router as ask_router
from app.api.debug import router as debug_router
from app.api.health import router as health_router
from app.api.items import router as items_router
from app.api.meetings import router as meetings_router
from app.api.personalization import router as personalization_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.request_id import RequestIdMiddleware


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(
        title="Austin Civic Radar API",
        version="0.1.0",
        description=(
            "Local-first civic-law intelligence API for Austin housing and zoning activity."
        ),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestIdMiddleware)
    app.include_router(admin_router)
    app.include_router(ask_router)
    app.include_router(debug_router)
    app.include_router(health_router)
    app.include_router(items_router)
    app.include_router(meetings_router)
    app.include_router(personalization_router)
    return app


app = create_app()
