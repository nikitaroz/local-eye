from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentChunk, Jurisdiction, LegalItem
from app.schemas.items import CitationChunk, ItemDetail, ItemDocument, ItemSummary


async def list_items(session: AsyncSession, status: str | None = None) -> list[ItemSummary]:
    stmt = (
        select(LegalItem, Jurisdiction.name)
        .join(Jurisdiction, Jurisdiction.id == LegalItem.jurisdiction_id)
        .order_by(LegalItem.created_at.desc(), LegalItem.title.asc())
    )
    if status:
        stmt = stmt.where(LegalItem.normalized_status == status)

    rows = (await session.execute(stmt)).all()
    return [
        ItemSummary(
            id=item.id,
            identifier=item.identifier,
            title=item.title,
            description=item.description,
            item_kind=item.item_kind,
            normalized_status=item.normalized_status,
            jurisdiction=jurisdiction_name,
            effective_at=item.effective_at,
            source_url=item.source_url,
        )
        for item, jurisdiction_name in rows
    ]


async def get_item_detail(session: AsyncSession, item_id: UUID) -> ItemDetail | None:
    item_row = (
        await session.execute(
            select(LegalItem, Jurisdiction.name)
            .join(Jurisdiction, Jurisdiction.id == LegalItem.jurisdiction_id)
            .where(LegalItem.id == item_id)
        )
    ).one_or_none()
    if item_row is None:
        return None

    item, jurisdiction_name = item_row
    documents = (
        await session.scalars(select(Document).where(Document.legal_item_id == item.id))
    ).all()
    document_responses: list[ItemDocument] = []
    for document in documents:
        chunks = (
            await session.scalars(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == document.id)
                .order_by(DocumentChunk.chunk_index.asc())
            )
        ).all()
        document_responses.append(
            ItemDocument(
                id=document.id,
                document_kind=document.document_kind,
                title=document.title,
                version=document.version,
                legal_status=document.legal_status,
                published_at=document.published_at,
                effective_at=document.effective_at,
                source_url=document.source_url,
                extraction_status=document.extraction_status,
                chunks=[
                    CitationChunk(
                        id=chunk.id,
                        chunk_index=chunk.chunk_index,
                        heading_path=chunk.heading_path,
                        section_identifier=chunk.section_identifier,
                        text=chunk.text,
                        token_count=chunk.token_count,
                        metadata=chunk.metadata_,
                    )
                    for chunk in chunks
                ],
            )
        )

    return ItemDetail(
        id=item.id,
        identifier=item.identifier,
        title=item.title,
        description=item.description,
        item_kind=item.item_kind,
        normalized_status=item.normalized_status,
        jurisdiction=jurisdiction_name,
        effective_at=item.effective_at,
        source_url=item.source_url,
        introduced_at=item.introduced_at,
        passed_at=item.passed_at,
        documents=document_responses,
    )
