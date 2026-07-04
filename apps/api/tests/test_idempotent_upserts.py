from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.hashing import content_hash
from app.models import (
    Document,
    DocumentChunk,
    ItemAction,
    Jurisdiction,
    LegalItem,
    Meeting,
    MeetingItem,
)
from app.models.legal import SourceRecord
from app.services.upserts import (
    upsert_document,
    upsert_document_chunk,
    upsert_item_action,
    upsert_jurisdiction,
    upsert_legal_item,
    upsert_meeting,
    upsert_meeting_item,
    upsert_source_record,
)


async def count_rows(session: AsyncSession, model: type[object]) -> int:
    return await session.scalar(select(func.count()).select_from(model)) or 0


async def count_jurisdictions(
    session: AsyncSession, source_type: str, source_identifier: str
) -> int:
    stmt = (
        select(func.count())
        .select_from(Jurisdiction)
        .where(
            Jurisdiction.source_type == source_type,
            Jurisdiction.source_identifier == source_identifier,
        )
    )
    return await session.scalar(stmt) or 0


async def count_source_records(
    session: AsyncSession, jurisdiction_id: object, external_id: str
) -> int:
    stmt = (
        select(func.count())
        .select_from(SourceRecord)
        .where(
            SourceRecord.jurisdiction_id == jurisdiction_id,
            SourceRecord.external_id == external_id,
        )
    )
    return await session.scalar(stmt) or 0


async def count_legal_items(
    session: AsyncSession, jurisdiction_id: object, external_id: str
) -> int:
    stmt = (
        select(func.count())
        .select_from(LegalItem)
        .where(
            LegalItem.jurisdiction_id == jurisdiction_id,
            LegalItem.external_id == external_id,
        )
    )
    return await session.scalar(stmt) or 0


async def count_for_parent(
    session: AsyncSession, model: type[object], column: object, value: object
) -> int:
    stmt = select(func.count()).select_from(model).where(column == value)
    return await session.scalar(stmt) or 0


async def count_meetings_by_external_id(
    session: AsyncSession, jurisdiction_id: object, external_id: str
) -> int:
    stmt = (
        select(func.count())
        .select_from(Meeting)
        .where(Meeting.jurisdiction_id == jurisdiction_id, Meeting.external_id == external_id)
    )
    return await session.scalar(stmt) or 0


async def test_core_upserts_are_idempotent(db_session: AsyncSession) -> None:
    jurisdiction = await upsert_jurisdiction(
        db_session,
        name="City of Austin",
        government_level="municipal",
        state="TX",
        source_type="legistar",
        source_identifier="austintexas",
    )
    same_jurisdiction = await upsert_jurisdiction(
        db_session,
        name="City of Austin",
        government_level="municipal",
        state="TX",
        source_type="legistar",
        source_identifier="austintexas",
    )

    assert same_jurisdiction.id == jurisdiction.id
    assert await count_jurisdictions(db_session, "legistar", "austintexas") == 1

    raw = {"MatterId": 100, "MatterTitle": "Housing test matter"}
    source_record = await upsert_source_record(
        db_session,
        jurisdiction_id=jurisdiction.id,
        source_type="legistar_matter",
        external_id="test-matter-100",
        source_url="https://webapi.legistar.com/v1/austintexas/Matters/100",
        raw_json=raw,
        content_hash=content_hash(raw),
    )
    same_source_record = await upsert_source_record(
        db_session,
        jurisdiction_id=jurisdiction.id,
        source_type="legistar_matter",
        external_id="test-matter-100",
        source_url="https://webapi.legistar.com/v1/austintexas/Matters/100",
        raw_json=raw,
        content_hash=content_hash(raw),
    )

    assert same_source_record.id == source_record.id
    assert await count_source_records(db_session, jurisdiction.id, "test-matter-100") == 1

    legal_item = await upsert_legal_item(
        db_session,
        jurisdiction_id=jurisdiction.id,
        external_id="test-matter-100",
        item_kind="matter",
        identifier="26-100",
        title="Housing test matter",
        description=None,
        normalized_status="proposed",
        source_url="https://example.test/matter/100",
    )
    same_legal_item = await upsert_legal_item(
        db_session,
        jurisdiction_id=jurisdiction.id,
        external_id="test-matter-100",
        item_kind="matter",
        identifier="26-100",
        title="Housing test matter updated",
        description="Updated description",
        normalized_status="proposed",
        source_url="https://example.test/matter/100",
    )

    assert same_legal_item.id == legal_item.id
    assert same_legal_item.title == "Housing test matter updated"
    assert await count_legal_items(db_session, jurisdiction.id, "test-matter-100") == 1

    action_hash = content_hash({"action": "Introduced", "date": "2026-01-01"})
    action = await upsert_item_action(
        db_session,
        legal_item_id=legal_item.id,
        action_text="Introduced",
        action_date=datetime(2026, 1, 1, tzinfo=UTC),
        body_name="City Council",
        source_record_id=source_record.id,
        content_hash=action_hash,
    )
    same_action = await upsert_item_action(
        db_session,
        legal_item_id=legal_item.id,
        action_text="Introduced",
        action_date=datetime(2026, 1, 1, tzinfo=UTC),
        body_name="City Council",
        source_record_id=source_record.id,
        content_hash=action_hash,
    )

    assert same_action.id == action.id
    assert (
        await count_for_parent(db_session, ItemAction, ItemAction.legal_item_id, legal_item.id) == 1
    )

    document_hash = content_hash("Document text")
    document = await upsert_document(
        db_session,
        legal_item_id=legal_item.id,
        source_record_id=source_record.id,
        document_kind="proposed_text",
        title="Draft ordinance",
        legal_status="proposed",
        source_url="https://example.test/doc/100",
        full_text="Document text",
        extraction_status="success",
        content_hash=document_hash,
    )
    same_document = await upsert_document(
        db_session,
        legal_item_id=legal_item.id,
        source_record_id=source_record.id,
        document_kind="proposed_text",
        title="Draft ordinance",
        legal_status="proposed",
        source_url="https://example.test/doc/100",
        full_text="Document text",
        extraction_status="success",
        content_hash=document_hash,
    )

    assert same_document.id == document.id
    assert await count_for_parent(db_session, Document, Document.legal_item_id, legal_item.id) == 1

    chunk = await upsert_document_chunk(
        db_session,
        document_id=document.id,
        chunk_index=0,
        heading_path=["Part 1"],
        section_identifier="1",
        text="Document text",
        token_count=2,
        metadata={"legal_status": "proposed"},
        content_hash=content_hash({"text": "Document text", "section": "1"}),
    )
    same_chunk = await upsert_document_chunk(
        db_session,
        document_id=document.id,
        chunk_index=0,
        heading_path=["Part 1"],
        section_identifier="1",
        text="Document text updated",
        token_count=3,
        metadata={"legal_status": "proposed"},
        content_hash=content_hash({"text": "Document text updated", "section": "1"}),
    )

    assert same_chunk.id == chunk.id
    assert same_chunk.text == "Document text updated"
    assert (
        await count_for_parent(db_session, DocumentChunk, DocumentChunk.document_id, document.id)
        == 1
    )

    meeting = await upsert_meeting(
        db_session,
        jurisdiction_id=jurisdiction.id,
        external_id="event-1",
        starts_at=datetime(2026, 2, 1, 15, 0, tzinfo=UTC),
        source_record_id=source_record.id,
        body_name="City Council",
    )
    same_meeting = await upsert_meeting(
        db_session,
        jurisdiction_id=jurisdiction.id,
        external_id="event-1",
        starts_at=datetime(2026, 2, 1, 15, 0, tzinfo=UTC),
        source_record_id=source_record.id,
        body_name="City Council",
        location="Austin City Hall",
    )

    assert same_meeting.id == meeting.id
    assert same_meeting.location == "Austin City Hall"
    assert await count_meetings_by_external_id(db_session, jurisdiction.id, "event-1") == 1

    meeting_item_hash = content_hash({"agenda": "1", "title": "Housing item"})
    meeting_item = await upsert_meeting_item(
        db_session,
        meeting_id=meeting.id,
        external_id="event-item-1",
        legal_item_id=legal_item.id,
        agenda_number="1",
        title="Housing item",
        source_record_id=source_record.id,
        content_hash=meeting_item_hash,
    )
    same_meeting_item = await upsert_meeting_item(
        db_session,
        meeting_id=meeting.id,
        external_id="event-item-1",
        legal_item_id=legal_item.id,
        agenda_number="1",
        title="Housing item updated",
        source_record_id=source_record.id,
        content_hash=meeting_item_hash,
    )

    assert same_meeting_item.id == meeting_item.id
    assert same_meeting_item.title == "Housing item updated"
    assert await count_for_parent(db_session, MeetingItem, MeetingItem.meeting_id, meeting.id) == 1
