from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.schemas.personalization import PersonalizedSummaryRequest, PersonalizedSummaryResponse
from app.services.personalization import get_personalized_summary

router = APIRouter(tags=["personalization"])
SESSION_DEPENDENCY = Depends(get_session)
SETTINGS_DEPENDENCY = Depends(get_settings)


@router.post("/personalized-summary", response_model=PersonalizedSummaryResponse)
async def personalized_summary(
    request: PersonalizedSummaryRequest,
    session: AsyncSession = SESSION_DEPENDENCY,
    settings: Settings = SETTINGS_DEPENDENCY,
) -> PersonalizedSummaryResponse:
    return await get_personalized_summary(
        session,
        request.preferences,
        settings,
        limit=request.limit,
    )
