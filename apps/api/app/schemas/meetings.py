from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class MeetingItemSummary(BaseModel):
    id: UUID
    legal_item_id: UUID | None
    agenda_number: str | None
    title: str
    disposition: str | None


class MeetingSummary(BaseModel):
    id: UUID
    external_id: str
    jurisdiction: str
    body_name: str | None
    meeting_type: str | None
    starts_at: datetime
    location: str | None
    agenda_url: str | None
    items: list[MeetingItemSummary]


class MeetingListResponse(BaseModel):
    meetings: list[MeetingSummary]
