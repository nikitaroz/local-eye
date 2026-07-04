from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Document,
    DocumentChunk,
    ItemAction,
    Jurisdiction,
    LegalItem,
    Meeting,
    MeetingItem,
    SourceRecord,
)
from app.rag.embeddings import deterministic_embedding, vector_literal


async def upsert_jurisdiction(
    session: AsyncSession,
    *,
    name: str,
    government_level: str,
    state: str,
    source_type: str,
    source_identifier: str,
) -> Jurisdiction:
    stmt = (
        insert(Jurisdiction)
        .values(
            name=name,
            government_level=government_level,
            state=state,
            source_type=source_type,
            source_identifier=source_identifier,
        )
        .on_conflict_do_update(
            index_elements=[Jurisdiction.source_type, Jurisdiction.source_identifier],
            set_={
                "name": name,
                "government_level": government_level,
                "state": state,
            },
        )
        .returning(Jurisdiction)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def upsert_source_record(
    session: AsyncSession,
    *,
    jurisdiction_id: UUID,
    source_type: str,
    external_id: str,
    source_url: str,
    raw_json: dict[str, Any],
    content_hash: str,
    source_last_modified_at: datetime | None = None,
) -> SourceRecord:
    stmt = (
        insert(SourceRecord)
        .values(
            jurisdiction_id=jurisdiction_id,
            source_type=source_type,
            external_id=external_id,
            source_url=source_url,
            raw_json=raw_json,
            content_hash=content_hash,
            source_last_modified_at=source_last_modified_at,
        )
        .on_conflict_do_update(
            index_elements=[
                SourceRecord.jurisdiction_id,
                SourceRecord.source_type,
                SourceRecord.external_id,
            ],
            set_={
                "source_url": source_url,
                "raw_json": raw_json,
                "content_hash": content_hash,
                "source_last_modified_at": source_last_modified_at,
                "ingested_at": func.now(),
            },
        )
        .returning(SourceRecord)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def upsert_legal_item(
    session: AsyncSession,
    *,
    jurisdiction_id: UUID,
    external_id: str,
    item_kind: str,
    identifier: str | None,
    title: str,
    description: str | None,
    normalized_status: str,
    introduced_at: datetime | None = None,
    passed_at: datetime | None = None,
    effective_at: datetime | None = None,
    source_url: str | None = None,
) -> LegalItem:
    stmt = (
        insert(LegalItem)
        .values(
            jurisdiction_id=jurisdiction_id,
            external_id=external_id,
            item_kind=item_kind,
            identifier=identifier,
            title=title,
            description=description,
            normalized_status=normalized_status,
            introduced_at=introduced_at,
            passed_at=passed_at,
            effective_at=effective_at,
            source_url=source_url,
        )
        .on_conflict_do_update(
            index_elements=[LegalItem.jurisdiction_id, LegalItem.item_kind, LegalItem.external_id],
            set_={
                "identifier": identifier,
                "title": title,
                "description": description,
                "normalized_status": normalized_status,
                "introduced_at": introduced_at,
                "passed_at": passed_at,
                "effective_at": effective_at,
                "source_url": source_url,
            },
        )
        .returning(LegalItem)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def upsert_item_action(
    session: AsyncSession,
    *,
    legal_item_id: UUID,
    action_text: str,
    source_record_id: UUID,
    content_hash: str,
    action_type: str | None = None,
    action_date: datetime | None = None,
    body_name: str | None = None,
) -> ItemAction:
    stmt = (
        insert(ItemAction)
        .values(
            legal_item_id=legal_item_id,
            action_type=action_type,
            action_text=action_text,
            action_date=action_date,
            body_name=body_name,
            source_record_id=source_record_id,
            content_hash=content_hash,
        )
        .on_conflict_do_update(
            index_elements=[ItemAction.legal_item_id, ItemAction.content_hash],
            set_={
                "action_type": action_type,
                "action_text": action_text,
                "action_date": action_date,
                "body_name": body_name,
                "source_record_id": source_record_id,
            },
        )
        .returning(ItemAction)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def upsert_document(
    session: AsyncSession,
    *,
    legal_item_id: UUID | None,
    document_kind: str,
    title: str,
    legal_status: str,
    source_url: str,
    content_hash: str,
    source_record_id: UUID | None = None,
    version: str | None = None,
    published_at: datetime | None = None,
    effective_at: datetime | None = None,
    full_text: str | None = None,
    extraction_status: str = "not_needed",
    extraction_error: str | None = None,
) -> Document:
    stmt = (
        insert(Document)
        .values(
            legal_item_id=legal_item_id,
            source_record_id=source_record_id,
            document_kind=document_kind,
            title=title,
            version=version,
            legal_status=legal_status,
            published_at=published_at,
            effective_at=effective_at,
            source_url=source_url,
            full_text=full_text,
            extraction_status=extraction_status,
            extraction_error=extraction_error,
            content_hash=content_hash,
        )
        .on_conflict_do_update(
            index_elements=[
                Document.legal_item_id,
                Document.document_kind,
                Document.source_url,
                Document.content_hash,
            ],
            set_={
                "source_record_id": source_record_id,
                "title": title,
                "version": version,
                "legal_status": legal_status,
                "published_at": published_at,
                "effective_at": effective_at,
                "full_text": full_text,
                "extraction_status": extraction_status,
                "extraction_error": extraction_error,
            },
        )
        .returning(Document)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def upsert_document_chunk(
    session: AsyncSession,
    *,
    document_id: UUID,
    chunk_index: int,
    text: str,
    content_hash: str,
    heading_path: list[str] | None = None,
    section_identifier: str | None = None,
    token_count: int | None = None,
    metadata: dict[str, Any] | None = None,
    embedding: list[float] | None = None,
) -> DocumentChunk:
    search_text = " ".join(
        value for value in [" ".join(heading_path or []), section_identifier or "", text] if value
    )
    embedding_literal = vector_literal(embedding or deterministic_embedding(search_text))
    stmt = (
        insert(DocumentChunk)
        .values(
            document_id=document_id,
            chunk_index=chunk_index,
            heading_path=heading_path or [],
            section_identifier=section_identifier,
            text=text,
            token_count=token_count,
            embedding=sql_text(f"'{embedding_literal}'::vector"),
            search_vector=func.to_tsvector("english", search_text),
            metadata_=metadata or {},
            content_hash=content_hash,
        )
        .on_conflict_do_update(
            index_elements=[DocumentChunk.document_id, DocumentChunk.chunk_index],
            set_={
                "heading_path": heading_path or [],
                "section_identifier": section_identifier,
                "text": text,
                "token_count": token_count,
                "embedding": sql_text(f"'{embedding_literal}'::vector"),
                "search_vector": func.to_tsvector("english", search_text),
                DocumentChunk.metadata_: metadata or {},
                "content_hash": content_hash,
            },
        )
        .returning(DocumentChunk)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def upsert_meeting(
    session: AsyncSession,
    *,
    jurisdiction_id: UUID,
    external_id: str,
    starts_at: datetime,
    source_record_id: UUID,
    body_name: str | None = None,
    meeting_type: str | None = None,
    location: str | None = None,
    agenda_url: str | None = None,
) -> Meeting:
    stmt = (
        insert(Meeting)
        .values(
            jurisdiction_id=jurisdiction_id,
            external_id=external_id,
            body_name=body_name,
            meeting_type=meeting_type,
            starts_at=starts_at,
            location=location,
            agenda_url=agenda_url,
            source_record_id=source_record_id,
        )
        .on_conflict_do_update(
            index_elements=[Meeting.jurisdiction_id, Meeting.external_id],
            set_={
                "body_name": body_name,
                "meeting_type": meeting_type,
                "starts_at": starts_at,
                "location": location,
                "agenda_url": agenda_url,
                "source_record_id": source_record_id,
            },
        )
        .returning(Meeting)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def upsert_meeting_item(
    session: AsyncSession,
    *,
    meeting_id: UUID,
    title: str,
    content_hash: str,
    external_id: str | None = None,
    legal_item_id: UUID | None = None,
    agenda_number: str | None = None,
    disposition: str | None = None,
    source_record_id: UUID | None = None,
) -> MeetingItem:
    conflict_columns = [MeetingItem.meeting_id, MeetingItem.external_id]
    if external_id is None:
        conflict_columns = [MeetingItem.meeting_id, MeetingItem.content_hash]

    stmt = (
        insert(MeetingItem)
        .values(
            meeting_id=meeting_id,
            legal_item_id=legal_item_id,
            external_id=external_id,
            agenda_number=agenda_number,
            title=title,
            disposition=disposition,
            source_record_id=source_record_id,
            content_hash=content_hash,
        )
        .on_conflict_do_update(
            index_elements=conflict_columns,
            set_={
                "legal_item_id": legal_item_id,
                "agenda_number": agenda_number,
                "title": title,
                "disposition": disposition,
                "source_record_id": source_record_id,
                "content_hash": content_hash,
            },
        )
        .returning(MeetingItem)
    )
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()
