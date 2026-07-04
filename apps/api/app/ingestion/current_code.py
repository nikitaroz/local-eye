import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.hashing import content_hash
from app.ingestion.status import determine_current_code_status
from app.services.upserts import (
    upsert_document,
    upsert_document_chunk,
    upsert_jurisdiction,
    upsert_legal_item,
    upsert_source_record,
)


class FixtureJurisdiction(BaseModel):
    name: str
    government_level: str
    state: str
    source_type: str
    source_identifier: str


class CurrentCodeFixture(BaseModel):
    external_id: str
    jurisdiction: FixtureJurisdiction
    source_url: HttpUrl
    retrieved_at: datetime
    publication_date: datetime | None = None
    effective_at: datetime | None = None
    code_section: str
    heading: str
    status_label: str
    is_current: bool
    topics: list[str] = Field(default_factory=list)
    raw_text: str


@dataclass(frozen=True)
class StructuralChunk:
    chunk_index: int
    heading_path: list[str]
    section_identifier: str
    text: str
    token_count: int
    metadata: dict[str, Any]


@dataclass(frozen=True)
class CurrentCodeIngestionResult:
    samples_seen: int
    source_records_upserted: int
    legal_items_upserted: int
    documents_upserted: int
    chunks_upserted: int


def default_fixture_dir() -> Path:
    return Path(__file__).resolve().parents[4] / "data" / "fixtures" / "current_code"


def load_current_code_fixtures(fixture_dir: Path | None = None) -> list[CurrentCodeFixture]:
    directory = fixture_dir or default_fixture_dir()
    fixtures: list[CurrentCodeFixture] = []
    for path in sorted(directory.glob("*.json")):
        fixtures.append(CurrentCodeFixture.model_validate_json(path.read_text(encoding="utf-8")))
    return fixtures


def chunk_current_code_fixture(fixture: CurrentCodeFixture) -> list[StructuralChunk]:
    status = determine_current_code_status(
        is_current=fixture.is_current, effective_at=fixture.effective_at
    )
    paragraphs = [paragraph.strip() for paragraph in fixture.raw_text.split("\n\n")]
    paragraphs = [paragraph for paragraph in paragraphs if paragraph]
    if not paragraphs:
        paragraphs = [fixture.raw_text.strip()]

    chunks: list[StructuralChunk] = []
    for index, paragraph in enumerate(paragraphs):
        metadata: dict[str, Any] = {
            "jurisdiction": fixture.jurisdiction.name,
            "legal_status": status,
            "document_kind": "current_code",
            "source_url": str(fixture.source_url),
            "retrieved_at": fixture.retrieved_at.isoformat(),
            "published_at": fixture.publication_date.isoformat()
            if fixture.publication_date
            else None,
            "effective_at": fixture.effective_at.isoformat() if fixture.effective_at else None,
            "status_label": fixture.status_label,
            "topics": fixture.topics,
        }
        chunks.append(
            StructuralChunk(
                chunk_index=index,
                heading_path=[fixture.heading],
                section_identifier=fixture.code_section,
                text=paragraph,
                token_count=len(paragraph.split()),
                metadata=metadata,
            )
        )
    return chunks


async def ingest_current_code_fixtures(
    session: AsyncSession, fixture_dir: Path | None = None, commit: bool = True
) -> CurrentCodeIngestionResult:
    fixtures = load_current_code_fixtures(fixture_dir)
    counts = {
        "source_records": 0,
        "legal_items": 0,
        "documents": 0,
        "chunks": 0,
    }

    for fixture in fixtures:
        status = determine_current_code_status(
            is_current=fixture.is_current, effective_at=fixture.effective_at
        )
        jurisdiction = await upsert_jurisdiction(
            session,
            name=fixture.jurisdiction.name,
            government_level=fixture.jurisdiction.government_level,
            state=fixture.jurisdiction.state,
            source_type=fixture.jurisdiction.source_type,
            source_identifier=fixture.jurisdiction.source_identifier,
        )
        raw_record = fixture.model_dump(mode="json")
        source_record = await upsert_source_record(
            session,
            jurisdiction_id=jurisdiction.id,
            source_type="current_code_fixture",
            external_id=fixture.external_id,
            source_url=str(fixture.source_url),
            raw_json=raw_record,
            content_hash=content_hash(raw_record),
            source_last_modified_at=fixture.publication_date or fixture.retrieved_at,
        )
        counts["source_records"] += 1

        legal_item = await upsert_legal_item(
            session,
            jurisdiction_id=jurisdiction.id,
            external_id=fixture.external_id,
            item_kind="code_section",
            identifier=fixture.code_section,
            title=fixture.heading,
            description=f"Current Austin code reference: {fixture.heading}.",
            normalized_status=status,
            introduced_at=None,
            passed_at=None,
            effective_at=fixture.effective_at,
            source_url=str(fixture.source_url),
        )
        counts["legal_items"] += 1

        document_payload = {
            "external_id": fixture.external_id,
            "heading": fixture.heading,
            "code_section": fixture.code_section,
            "raw_text": fixture.raw_text,
            "status": status,
        }
        document = await upsert_document(
            session,
            legal_item_id=legal_item.id,
            source_record_id=source_record.id,
            document_kind="current_code",
            title=fixture.heading,
            version="curated-fixture",
            legal_status=status,
            published_at=fixture.publication_date or fixture.retrieved_at,
            effective_at=fixture.effective_at,
            source_url=str(fixture.source_url),
            full_text=fixture.raw_text,
            extraction_status="not_needed",
            content_hash=content_hash(document_payload),
        )
        counts["documents"] += 1

        for chunk in chunk_current_code_fixture(fixture):
            chunk_payload = {
                "document_id": str(document.id),
                "chunk_index": chunk.chunk_index,
                "section_identifier": chunk.section_identifier,
                "text": chunk.text,
                "metadata": chunk.metadata,
            }
            await upsert_document_chunk(
                session,
                document_id=document.id,
                chunk_index=chunk.chunk_index,
                heading_path=chunk.heading_path,
                section_identifier=chunk.section_identifier,
                text=chunk.text,
                token_count=chunk.token_count,
                metadata=chunk.metadata,
                content_hash=content_hash(chunk_payload),
            )
            counts["chunks"] += 1

    if commit:
        await session.commit()
    return CurrentCodeIngestionResult(
        samples_seen=len(fixtures),
        source_records_upserted=counts["source_records"],
        legal_items_upserted=counts["legal_items"],
        documents_upserted=counts["documents"],
        chunks_upserted=counts["chunks"],
    )


def fixtures_to_json_debug(fixtures: list[CurrentCodeFixture]) -> str:
    return json.dumps([fixture.model_dump(mode="json") for fixture in fixtures], indent=2)
