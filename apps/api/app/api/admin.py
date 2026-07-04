from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_session
from app.ingestion.current_code import ingest_current_code_fixtures
from app.ingestion.legistar import ingest_legistar_fixtures
from app.schemas.items import CurrentCodeIngestionResponse, LegistarIngestionResponse

router = APIRouter(prefix="/admin", tags=["admin"])
SESSION_DEPENDENCY = Depends(get_session)


def require_admin_token(x_admin_token: str | None = Header(default=None)) -> None:
    if x_admin_token != get_settings().admin_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin token")


@router.post(
    "/ingest/current-code",
    response_model=CurrentCodeIngestionResponse,
    dependencies=[Depends(require_admin_token)],
)
async def ingest_current_code(
    session: AsyncSession = SESSION_DEPENDENCY,
) -> CurrentCodeIngestionResponse:
    result = await ingest_current_code_fixtures(session)
    return CurrentCodeIngestionResponse(**result.__dict__)


@router.post(
    "/ingest/legistar",
    response_model=LegistarIngestionResponse,
    dependencies=[Depends(require_admin_token)],
)
async def ingest_legistar(
    session: AsyncSession = SESSION_DEPENDENCY,
) -> LegistarIngestionResponse:
    result = await ingest_legistar_fixtures(session)
    return LegistarIngestionResponse(**result.__dict__)
