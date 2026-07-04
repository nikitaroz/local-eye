from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import text as sql_text

from app.db.base import Base, TimestampMixin, UuidPrimaryKeyMixin
from app.db.types import Vector


class Jurisdiction(Base, UuidPrimaryKeyMixin):
    __tablename__ = "jurisdictions"
    __table_args__ = (UniqueConstraint("source_type", "source_identifier"),)

    name: Mapped[str] = mapped_column(Text, nullable=False)
    government_level: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    source_identifier: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql_text("now()"), nullable=False
    )

    source_records: Mapped[list["SourceRecord"]] = relationship(back_populates="jurisdiction")
    legal_items: Mapped[list["LegalItem"]] = relationship(back_populates="jurisdiction")
    meetings: Mapped[list["Meeting"]] = relationship(back_populates="jurisdiction")


class SourceRecord(Base, UuidPrimaryKeyMixin):
    __tablename__ = "source_records"
    __table_args__ = (
        UniqueConstraint("jurisdiction_id", "source_type", "external_id"),
        Index("ix_source_records_raw_json", "raw_json", postgresql_using="gin"),
    )

    jurisdiction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    source_last_modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql_text("now()"), nullable=False
    )

    jurisdiction: Mapped[Jurisdiction] = relationship(back_populates="source_records")


class LegalItem(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "legal_items"
    __table_args__ = (
        UniqueConstraint("jurisdiction_id", "item_kind", "external_id"),
        Index(
            "ix_legal_items_status_intro",
            "jurisdiction_id",
            "normalized_status",
            "introduced_at",
        ),
    )

    jurisdiction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="CASCADE"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    item_kind: Mapped[str] = mapped_column(Text, nullable=False)
    identifier: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    normalized_status: Mapped[str] = mapped_column(Text, nullable=False)
    introduced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    passed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_url: Mapped[str | None] = mapped_column(Text)
    current_version_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))

    jurisdiction: Mapped[Jurisdiction] = relationship(back_populates="legal_items")


class ItemAction(Base, UuidPrimaryKeyMixin):
    __tablename__ = "item_actions"
    __table_args__ = (UniqueConstraint("legal_item_id", "content_hash"),)

    legal_item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("legal_items.id", ondelete="CASCADE"), nullable=False
    )
    action_type: Mapped[str | None] = mapped_column(Text)
    action_text: Mapped[str] = mapped_column(Text, nullable=False)
    action_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    body_name: Mapped[str | None] = mapped_column(Text)
    source_record_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="CASCADE"), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)


class Document(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("legal_item_id", "document_kind", "source_url", "content_hash"),
        Index("ix_documents_status_kind", "legal_status", "document_kind"),
    )

    legal_item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("legal_items.id", ondelete="CASCADE")
    )
    source_record_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="SET NULL")
    )
    document_kind: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str | None] = mapped_column(Text)
    legal_status: Mapped[str] = mapped_column(Text, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    full_text: Mapped[str | None] = mapped_column(Text)
    extraction_status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="not_needed"
    )
    extraction_error: Mapped[str | None] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)


class DocumentChunk(Base, UuidPrimaryKeyMixin):
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index"),
        Index("ix_document_chunks_content_hash", "content_hash"),
        Index("ix_document_chunks_search_vector", "search_vector", postgresql_using="gin"),
    )

    document_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    heading_path: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default="{}"
    )
    section_identifier: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(Integer)
    embedding: Mapped[Any | None] = mapped_column(Vector(1536), nullable=True)
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR)
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default="{}"
    )
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql_text("now()"), nullable=False
    )


class Meeting(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "meetings"
    __table_args__ = (UniqueConstraint("jurisdiction_id", "external_id"),)

    jurisdiction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="CASCADE"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    body_name: Mapped[str | None] = mapped_column(Text)
    meeting_type: Mapped[str | None] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str | None] = mapped_column(Text)
    agenda_url: Mapped[str | None] = mapped_column(Text)
    source_record_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="CASCADE"), nullable=False
    )

    jurisdiction: Mapped[Jurisdiction] = relationship(back_populates="meetings")


class MeetingItem(Base, UuidPrimaryKeyMixin):
    __tablename__ = "meeting_items"
    __table_args__ = (
        UniqueConstraint("meeting_id", "external_id", name="uq_meeting_items_external_id"),
        UniqueConstraint("meeting_id", "content_hash", name="uq_meeting_items_content_hash"),
    )

    meeting_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False
    )
    legal_item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("legal_items.id", ondelete="SET NULL")
    )
    external_id: Mapped[str | None] = mapped_column(Text)
    agenda_number: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    disposition: Mapped[str | None] = mapped_column(Text)
    source_record_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="SET NULL")
    )
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)


class RetrievalDebugRun(Base):
    __tablename__ = "retrieval_debug_runs"

    request_id: Mapped[str] = mapped_column(Text, primary_key=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    lexical_results: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    vector_results: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    fused_results: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    selected_context: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    timings_ms: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql_text("now()"), nullable=False
    )
