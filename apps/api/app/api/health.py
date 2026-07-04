from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.db.health import check_database
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    settings = get_settings()
    database = await check_database(settings.database_url)
    status = "ok" if database else "degraded"
    return HealthResponse(
        status=status,
        service="austin-civic-radar-api",
        environment=settings.environment,
        database=database,
        request_id=getattr(request.state, "request_id", None),
    )
