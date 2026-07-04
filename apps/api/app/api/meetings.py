from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.schemas.meetings import MeetingListResponse
from app.services.meetings import list_upcoming_meetings

router = APIRouter(prefix="/meetings", tags=["meetings"])
SESSION_DEPENDENCY = Depends(get_session)
FROM_DATE_QUERY = Query(default=None)
LIMIT_QUERY = Query(default=10, ge=1, le=50)


@router.get("/upcoming", response_model=MeetingListResponse)
async def get_upcoming_meetings(
    from_date: datetime | None = FROM_DATE_QUERY,
    limit: int = LIMIT_QUERY,
    session: AsyncSession = SESSION_DEPENDENCY,
) -> MeetingListResponse:
    return MeetingListResponse(
        meetings=await list_upcoming_meetings(session, from_date=from_date, limit=limit)
    )
