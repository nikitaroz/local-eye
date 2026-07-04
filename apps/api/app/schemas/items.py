from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CitationChunk(BaseModel):
    id: UUID
    chunk_index: int
    heading_path: list[str]
    section_identifier: str | None
    text: str
    token_count: int | None
    metadata: dict[str, object]


class ItemDocument(BaseModel):
    id: UUID
    document_kind: str
    title: str
    version: str | None
    legal_status: str
    published_at: datetime | None
    effective_at: datetime | None
    source_url: str
    extraction_status: str
    chunks: list[CitationChunk] = []


class ItemSummary(BaseModel):
    id: UUID
    identifier: str | None
    title: str
    description: str | None
    item_kind: str
    normalized_status: str
    jurisdiction: str
    effective_at: datetime | None
    source_url: str | None


class ItemDetail(ItemSummary):
    model_config = ConfigDict(from_attributes=True)

    introduced_at: datetime | None
    passed_at: datetime | None
    documents: list[ItemDocument]


class ItemListResponse(BaseModel):
    items: list[ItemSummary]


class CurrentCodeIngestionResponse(BaseModel):
    samples_seen: int
    source_records_upserted: int
    legal_items_upserted: int
    documents_upserted: int
    chunks_upserted: int


class LegistarIngestionResponse(BaseModel):
    samples_seen: int
    source_records_upserted: int
    legal_items_upserted: int
    item_actions_upserted: int
    documents_upserted: int
    meetings_upserted: int
    meeting_items_upserted: int
