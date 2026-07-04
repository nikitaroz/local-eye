from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Jurisdiction, Meeting, MeetingItem
from app.schemas.meetings import MeetingItemSummary, MeetingSummary


async def list_upcoming_meetings(
    session: AsyncSession, from_date: datetime | None = None, limit: int = 10
) -> list[MeetingSummary]:
    starts_from = from_date or datetime.now(UTC)
    stmt = (
        select(Meeting, Jurisdiction.name)
        .join(Jurisdiction, Jurisdiction.id == Meeting.jurisdiction_id)
        .where(Meeting.starts_at >= starts_from)
        .order_by(Meeting.starts_at.asc())
        .limit(limit)
    )

    rows = (await session.execute(stmt)).all()
    meetings: list[MeetingSummary] = []
    for meeting, jurisdiction_name in rows:
        item_rows = (
            await session.scalars(
                select(MeetingItem)
                .where(MeetingItem.meeting_id == meeting.id)
                .order_by(MeetingItem.agenda_number.asc().nullslast(), MeetingItem.title.asc())
            )
        ).all()
        meetings.append(
            MeetingSummary(
                id=meeting.id,
                external_id=meeting.external_id,
                jurisdiction=jurisdiction_name,
                body_name=meeting.body_name,
                meeting_type=meeting.meeting_type,
                starts_at=meeting.starts_at,
                location=meeting.location,
                agenda_url=meeting.agenda_url,
                items=[
                    MeetingItemSummary(
                        id=item.id,
                        legal_item_id=item.legal_item_id,
                        agenda_number=item.agenda_number,
                        title=item.title,
                        disposition=item.disposition,
                    )
                    for item in item_rows
                ],
            )
        )
    return meetings
