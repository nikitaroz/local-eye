from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_session
from app.models import RetrievalDebugRun
from app.schemas.debug import RetrievalDebugResponse

router = APIRouter(prefix="/debug", tags=["debug"])
SESSION_DEPENDENCY = Depends(get_session)


@router.get("/retrieval/{request_id}", response_model=RetrievalDebugResponse)
async def get_retrieval_debug(
    request_id: str, session: AsyncSession = SESSION_DEPENDENCY
) -> RetrievalDebugResponse:
    if get_settings().environment != "development":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    debug_run = await session.get(RetrievalDebugRun, request_id)
    if debug_run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Debug run not found")
    return RetrievalDebugResponse.model_validate(debug_run, from_attributes=True)
