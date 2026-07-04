from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.current_code import ingest_current_code_fixtures, load_current_code_fixtures
from app.models import Document, DocumentChunk, LegalItem, SourceRecord


async def count_rows(session: AsyncSession, model: type[object], *where: object) -> int:
    stmt = select(func.count()).select_from(model)
    for condition in where:
        stmt = stmt.where(condition)
    return await session.scalar(stmt) or 0


async def test_current_code_fixture_ingestion_is_idempotent(db_session: AsyncSession) -> None:
    fixtures = load_current_code_fixtures()

    first = await ingest_current_code_fixtures(db_session, commit=False)
    second = await ingest_current_code_fixtures(db_session, commit=False)

    assert first.samples_seen == len(fixtures)
    assert second.samples_seen == len(fixtures)
    assert await count_rows(
        db_session, SourceRecord, SourceRecord.source_type == "current_code_fixture"
    ) == len(fixtures)
    assert await count_rows(db_session, LegalItem, LegalItem.item_kind == "code_section") == len(
        fixtures
    )
    assert await count_rows(db_session, Document, Document.document_kind == "current_code") == len(
        fixtures
    )
    current_code_document_ids = select(Document.id).where(Document.document_kind == "current_code")
    assert await count_rows(
        db_session, DocumentChunk, DocumentChunk.document_id.in_(current_code_document_ids)
    ) == sum(len(fixture.raw_text.split("\n\n")) for fixture in fixtures)

    item = (
        await db_session.scalars(select(LegalItem).where(LegalItem.item_kind == "code_section"))
    ).first()
    assert item is not None
    assert item.normalized_status == "effective"
    assert item.item_kind == "code_section"

    document = (
        await db_session.scalars(select(Document).where(Document.document_kind == "current_code"))
    ).first()
    assert document is not None
    assert document.document_kind == "current_code"
    assert document.legal_status == "effective"
    assert document.source_url.startswith("https://")

    chunk = (
        await db_session.scalars(
            select(DocumentChunk).where(DocumentChunk.document_id.in_(current_code_document_ids))
        )
    ).first()
    assert chunk is not None
    assert chunk.metadata_["legal_status"] == "effective"
    assert chunk.metadata_["document_kind"] == "current_code"
    assert chunk.section_identifier is not None
