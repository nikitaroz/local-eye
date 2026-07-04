from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.legistar import ingest_legistar_fixtures, load_legistar_fixtures
from app.ingestion.status import determine_legistar_matter_status
from app.models import Document, LegalItem, Meeting, MeetingItem, SourceRecord


def stable_sample_fixture_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "data" / "fixtures" / "legistar_sample_only"


async def count_legistar_rows(session: AsyncSession, model: type[object], *where: object) -> int:
    stmt = select(func.count()).select_from(model)
    for condition in where:
        stmt = stmt.where(condition)
    return await session.scalar(stmt) or 0


def test_legistar_fixture_normalizes_matter_status() -> None:
    fixture = load_legistar_fixtures(stable_sample_fixture_dir())[0]
    matter = fixture.matters[0]

    assert matter["MatterTypeName"] == "Zoning and Neighborhood Plan Amendments"
    assert determine_legistar_matter_status(matter) == "proposed"


async def test_legistar_fixture_ingestion_is_idempotent(db_session: AsyncSession) -> None:
    first = await ingest_legistar_fixtures(db_session, stable_sample_fixture_dir(), commit=False)
    second = await ingest_legistar_fixtures(db_session, stable_sample_fixture_dir(), commit=False)

    assert first.samples_seen == 1
    assert second.samples_seen == 1
    assert (
        await count_legistar_rows(
            db_session,
            SourceRecord,
            SourceRecord.source_type == "legistar_matter",
            SourceRecord.external_id == "28436",
        )
        == 1
    )
    assert (
        await count_legistar_rows(
            db_session,
            SourceRecord,
            SourceRecord.source_type == "legistar_event",
            SourceRecord.external_id == "4073",
        )
        == 1
    )
    assert (
        await count_legistar_rows(
            db_session,
            LegalItem,
            LegalItem.item_kind == "municipal_matter",
            LegalItem.external_id == "28436",
        )
        == 1
    )
    for title in ["Draft Ordinance", "Staff Report", "Recommendation for Action"]:
        assert (
            await count_legistar_rows(
                db_session,
                Document,
                Document.legal_status == "proposed",
                Document.legal_item_id.in_(
                    select(LegalItem.id).where(LegalItem.external_id == "28436")
                ),
                Document.title == title,
            )
            >= 1
        )
    assert await count_legistar_rows(db_session, Meeting, Meeting.external_id == "4073") == 1

    item = (
        await db_session.scalars(
            select(LegalItem).where(
                LegalItem.item_kind == "municipal_matter", LegalItem.external_id == "28436"
            )
        )
    ).one()
    assert item.identifier == "26-1920"
    assert item.normalized_status == "proposed"
    assert item.effective_at is None
    assert "Title 25" in item.title

    document = (
        await db_session.scalars(
            select(Document)
            .where(Document.title == "Draft Ordinance", Document.legal_item_id == item.id)
            .limit(1)
        )
    ).one()
    assert document.document_kind == "proposed_ordinance"
    assert document.extraction_status == "not_extracted"
    assert document.full_text is None

    meeting = (await db_session.scalars(select(Meeting).where(Meeting.external_id == "4073"))).one()
    assert meeting.body_name == "City Council"
    assert meeting.starts_at == datetime.fromisoformat("2026-05-28T10:00:00-05:00")

    meeting_item = (
        await db_session.scalars(
            select(MeetingItem).where(
                MeetingItem.meeting_id == meeting.id, MeetingItem.legal_item_id == item.id
            )
        )
    ).one()
    assert meeting_item.legal_item_id == item.id
    assert meeting_item.agenda_number == "111."
