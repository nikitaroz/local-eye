import asyncio
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.hashing import content_hash
from app.ingestion.status import determine_legistar_matter_status
from app.models import LegalItem, SourceRecord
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

AUSTIN_TZ = ZoneInfo("America/Chicago")
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
TOPIC_TERMS = (
    "housing",
    "zoning",
    "rezoning",
    "residential",
    "residence",
    "homestead",
    "dwelling",
    "multifamily",
    "multi-family",
    "property",
    "properties",
    "development",
    "developer",
    "rental",
    "short-term rental",
    "short term rental",
    "str",
    "land use",
    "site plan",
    "subdivision",
    "pud",
    "planned unit development",
    "title 25",
)


class LegistarFixtureJurisdiction(BaseModel):
    name: str
    government_level: str
    state: str
    source_type: str
    source_identifier: str


class LegistarFixture(BaseModel):
    fixture_name: str
    retrieved_at: datetime
    base_url: HttpUrl
    jurisdiction: LegistarFixtureJurisdiction
    matters: list[dict[str, Any]] = Field(default_factory=list)
    matter_histories: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    matter_attachments: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    events: list[dict[str, Any]] = Field(default_factory=list)
    event_items: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)


@dataclass(frozen=True)
class LegistarIngestionResult:
    samples_seen: int
    source_records_upserted: int
    legal_items_upserted: int
    item_actions_upserted: int
    documents_upserted: int
    meetings_upserted: int
    meeting_items_upserted: int


@dataclass(frozen=True)
class LegistarFetchResult:
    snapshot: LegistarFixture
    matters_seen: int
    event_items_seen: int
    matters_selected: int
    events_selected: int


def default_fixture_dir() -> Path:
    return Path(__file__).resolve().parents[4] / "data" / "fixtures" / "legistar"


def load_legistar_fixtures(fixture_dir: Path | None = None) -> list[LegistarFixture]:
    directory = fixture_dir or default_fixture_dir()
    fixtures: list[LegistarFixture] = []
    for path in sorted(directory.glob("*.json")):
        fixtures.append(LegistarFixture.model_validate_json(path.read_text(encoding="utf-8")))
    return fixtures


def live_fixture_path(fixture_dir: Path | None = None) -> Path:
    return (fixture_dir or default_fixture_dir()) / "austin_legistar_live_sample.json"


def sanitize_legistar_payload(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: None if key.endswith("Binary") else sanitize_legistar_payload(inner_value)
            for key, inner_value in value.items()
        }
    if isinstance(value, list):
        return [sanitize_legistar_payload(item) for item in value]
    if isinstance(value, str):
        return EMAIL_RE.sub("[redacted-email]", value)
    return value


def text_matches_topic(*values: Any) -> bool:
    haystack = " ".join(str(value or "") for value in values).lower()
    return any(term in haystack for term in TOPIC_TERMS)


def matter_matches_topic(matter: dict[str, Any]) -> bool:
    return text_matches_topic(
        matter.get("MatterTitle"),
        matter.get("MatterName"),
        matter.get("MatterTypeName"),
        matter.get("MatterRequester"),
    )


def event_item_matches_topic(event_item: dict[str, Any]) -> bool:
    return text_matches_topic(
        event_item.get("EventItemTitle"),
        event_item.get("EventItemMatterType"),
        event_item.get("EventItemMatterFile"),
    )


async def fetch_json_with_retries(
    client: httpx.AsyncClient,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    retries: int = 2,
    polite_delay_seconds: float = 0.15,
) -> Any:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = await client.get(path, params=params)
            response.raise_for_status()
            if polite_delay_seconds > 0:
                await asyncio.sleep(polite_delay_seconds)
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            last_error = exc
            if attempt >= retries:
                raise
            await asyncio.sleep(0.5 * (attempt + 1))
    raise RuntimeError("unreachable Legistar retry state") from last_error


async def fetch_legistar_snapshot(
    *,
    base_url: str,
    recent_matter_limit: int = 300,
    event_limit: int = 25,
    min_matters: int = 75,
    max_matters: int = 125,
) -> LegistarFetchResult:
    selected_matters_by_id: dict[str, dict[str, Any]] = {}
    selected_event_items_by_event_id: dict[str, list[dict[str, Any]]] = {}
    selected_events: list[dict[str, Any]] = []
    event_items_seen = 0

    timeout = httpx.Timeout(20.0, connect=10.0)
    async with httpx.AsyncClient(base_url=base_url.rstrip("/"), timeout=timeout) as client:
        recent_matters = await fetch_json_with_retries(
            client,
            "/Matters",
            params={"$top": recent_matter_limit, "$orderby": "MatterIntroDate desc"},
        )
        if not isinstance(recent_matters, list):
            raise ValueError("Legistar Matters endpoint did not return a list")

        for matter in recent_matters:
            if isinstance(matter, dict) and matter_matches_topic(matter):
                selected_matters_by_id[str(matter["MatterId"])] = matter
                if len(selected_matters_by_id) >= max_matters:
                    break

        events = await fetch_json_with_retries(
            client,
            "/Events",
            params={"$top": event_limit, "$orderby": "EventDate desc"},
        )
        if not isinstance(events, list):
            raise ValueError("Legistar Events endpoint did not return a list")

        for event in events:
            if not isinstance(event, dict) or event.get("EventId") is None:
                continue
            event_id = str(event["EventId"])
            event_items = await fetch_json_with_retries(client, f"/Events/{event_id}/EventItems")
            if not isinstance(event_items, list):
                continue
            event_items_seen += len(event_items)
            relevant_items: list[dict[str, Any]] = []
            for event_item in event_items:
                if not isinstance(event_item, dict):
                    continue
                matter_id = event_item.get("EventItemMatterId")
                is_relevant = event_item_matches_topic(event_item)
                if matter_id is not None and str(matter_id) in selected_matters_by_id:
                    is_relevant = True
                if not is_relevant:
                    continue
                relevant_items.append(event_item)
                if matter_id is not None and len(selected_matters_by_id) < max_matters:
                    matter_key = str(matter_id)
                    if matter_key not in selected_matters_by_id:
                        matter = await fetch_json_with_retries(client, f"/Matters/{matter_key}")
                        if isinstance(matter, dict):
                            selected_matters_by_id[matter_key] = matter
            if relevant_items:
                selected_events.append(event)
                selected_event_items_by_event_id[event_id] = relevant_items

        if len(selected_matters_by_id) < min_matters:
            for matter in recent_matters:
                if not isinstance(matter, dict) or matter.get("MatterId") is None:
                    continue
                selected_matters_by_id.setdefault(str(matter["MatterId"]), matter)
                if len(selected_matters_by_id) >= min(min_matters, max_matters):
                    break

        matter_histories: dict[str, list[dict[str, Any]]] = {}
        matter_attachments: dict[str, list[dict[str, Any]]] = {}
        for matter_id in selected_matters_by_id:
            histories = await fetch_json_with_retries(client, f"/Matters/{matter_id}/Histories")
            attachments = await fetch_json_with_retries(client, f"/Matters/{matter_id}/Attachments")
            matter_histories[matter_id] = histories if isinstance(histories, list) else []
            matter_attachments[matter_id] = attachments if isinstance(attachments, list) else []

    raw_snapshot = {
        "fixture_name": "Austin Legistar live controlled housing/zoning sample",
        "retrieved_at": datetime.now(UTC).isoformat(),
        "base_url": base_url.rstrip("/"),
        "jurisdiction": {
            "name": "City of Austin",
            "government_level": "municipal",
            "state": "TX",
            "source_type": "legistar",
            "source_identifier": "austintexas",
        },
        "matters": list(selected_matters_by_id.values()),
        "matter_histories": matter_histories,
        "matter_attachments": matter_attachments,
        "events": selected_events,
        "event_items": selected_event_items_by_event_id,
    }
    snapshot = LegistarFixture.model_validate(sanitize_legistar_payload(raw_snapshot))
    return LegistarFetchResult(
        snapshot=snapshot,
        matters_seen=len(recent_matters),
        event_items_seen=event_items_seen,
        matters_selected=len(selected_matters_by_id),
        events_selected=len(selected_events),
    )


def save_legistar_sample(snapshot: LegistarFixture, fixture_dir: Path | None = None) -> Path:
    """Persist a fetched snapshot as the checked-in live sample JSON."""
    output_path = live_fixture_path(fixture_dir)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(snapshot.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return output_path


def parse_legistar_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=AUSTIN_TZ)
    return parsed


def parse_legistar_event_start(event: dict[str, Any]) -> datetime:
    event_date = parse_legistar_datetime(event.get("EventDate"))
    if event_date is None:
        raise ValueError("Legistar event is missing EventDate")

    event_time = str(event.get("EventTime") or "").strip()
    if event_time:
        parsed_time = datetime.strptime(event_time, "%I:%M %p").time()
    else:
        parsed_time = time.min
    return datetime.combine(event_date.date(), parsed_time, tzinfo=event_date.tzinfo)


def legistar_matter_url(base_url: str, matter_id: int | str) -> str:
    return f"{base_url.rstrip('/')}/Matters/{matter_id}"


def legistar_event_url(base_url: str, event_id: int | str) -> str:
    return f"{base_url.rstrip('/')}/Events/{event_id}"


def classify_attachment_kind(name: str) -> str:
    normalized = name.strip().lower()
    if "staff" in normalized:
        return "staff_report"
    if "ordinance" in normalized:
        return "proposed_ordinance"
    if "recommendation" in normalized:
        return "recommendation_for_action"
    return "supporting_attachment"


async def ingest_legistar_snapshots(
    session: AsyncSession, snapshots: list[LegistarFixture], commit: bool = True
) -> LegistarIngestionResult:
    counts = {
        "source_records": 0,
        "legal_items": 0,
        "item_actions": 0,
        "documents": 0,
        "meetings": 0,
        "meeting_items": 0,
    }

    for fixture in snapshots:
        base_url = str(fixture.base_url)
        jurisdiction = await upsert_jurisdiction(
            session,
            name=fixture.jurisdiction.name,
            government_level=fixture.jurisdiction.government_level,
            state=fixture.jurisdiction.state,
            source_type=fixture.jurisdiction.source_type,
            source_identifier=fixture.jurisdiction.source_identifier,
        )
        legal_items_by_matter_id = {}
        matter_source_records_by_id = {}

        for matter in fixture.matters:
            matter_id = str(matter["MatterId"])
            source_record = await upsert_source_record(
                session,
                jurisdiction_id=jurisdiction.id,
                source_type="legistar_matter",
                external_id=matter_id,
                source_url=legistar_matter_url(base_url, matter_id),
                raw_json=matter,
                content_hash=content_hash(matter),
                source_last_modified_at=parse_legistar_datetime(
                    matter.get("MatterLastModifiedUtc")
                ),
            )
            counts["source_records"] += 1
            matter_source_records_by_id[matter_id] = source_record

            status = determine_legistar_matter_status(matter)
            legal_item = await upsert_legal_item(
                session,
                jurisdiction_id=jurisdiction.id,
                external_id=matter_id,
                item_kind="municipal_matter",
                identifier=matter.get("MatterFile"),
                title=matter.get("MatterTitle") or matter.get("MatterName") or matter_id,
                description=matter.get("MatterTypeName"),
                normalized_status=status,
                introduced_at=parse_legistar_datetime(matter.get("MatterIntroDate")),
                passed_at=parse_legistar_datetime(matter.get("MatterPassedDate")),
                effective_at=None,
                source_url=legistar_matter_url(base_url, matter_id),
            )
            counts["legal_items"] += 1
            legal_items_by_matter_id[matter_id] = legal_item

            for history in fixture.matter_histories.get(matter_id, []):
                action_payload = {
                    "matter_id": matter_id,
                    "history": history,
                }
                await upsert_item_action(
                    session,
                    legal_item_id=legal_item.id,
                    action_type=history.get("MatterHistoryActionName"),
                    action_text=history.get("MatterHistoryActionText")
                    or history.get("MatterHistoryActionName")
                    or "Legistar action",
                    action_date=parse_legistar_datetime(history.get("MatterHistoryActionDate")),
                    body_name=history.get("MatterHistoryBodyName"),
                    source_record_id=source_record.id,
                    content_hash=content_hash(action_payload),
                )
                counts["item_actions"] += 1

            for attachment in fixture.matter_attachments.get(matter_id, []):
                attachment_url = attachment.get("MatterAttachmentHyperlink")
                if not attachment_url:
                    continue
                name = attachment.get("MatterAttachmentName") or "Legistar attachment"
                document_payload = {
                    "matter_id": matter_id,
                    "attachment": attachment,
                    "legal_status": status,
                }
                await upsert_document(
                    session,
                    legal_item_id=legal_item.id,
                    source_record_id=source_record.id,
                    document_kind=classify_attachment_kind(str(name)),
                    title=str(name),
                    version=attachment.get("MatterAttachmentMatterVersion"),
                    legal_status=status,
                    published_at=parse_legistar_datetime(
                        attachment.get("MatterAttachmentLastModifiedUtc")
                    ),
                    effective_at=None,
                    source_url=str(attachment_url),
                    full_text=None,
                    extraction_status="not_extracted",
                    extraction_error="Fixture ingestion stores Legistar attachment metadata only.",
                    content_hash=content_hash(document_payload),
                )
                counts["documents"] += 1

        for event in fixture.events:
            event_id = str(event["EventId"])
            event_source_record = await upsert_source_record(
                session,
                jurisdiction_id=jurisdiction.id,
                source_type="legistar_event",
                external_id=event_id,
                source_url=legistar_event_url(base_url, event_id),
                raw_json=event,
                content_hash=content_hash(event),
                source_last_modified_at=parse_legistar_datetime(event.get("EventLastModifiedUtc")),
            )
            counts["source_records"] += 1

            meeting = await upsert_meeting(
                session,
                jurisdiction_id=jurisdiction.id,
                external_id=event_id,
                body_name=event.get("EventBodyName", "").strip() or None,
                meeting_type=event.get("EventAgendaStatusName"),
                starts_at=parse_legistar_event_start(event),
                location=event.get("EventLocation"),
                agenda_url=event.get("EventAgendaFile") or event.get("EventInSiteURL"),
                source_record_id=event_source_record.id,
            )
            counts["meetings"] += 1

            for event_item in fixture.event_items.get(event_id, []):
                event_item_matter_id = event_item.get("EventItemMatterId")
                linked_legal_item: LegalItem | None = None
                if event_item_matter_id is not None:
                    linked_legal_item = legal_items_by_matter_id.get(str(event_item_matter_id))
                linked_source_record: SourceRecord | None = None
                if event_item_matter_id is not None:
                    linked_source_record = matter_source_records_by_id.get(
                        str(event_item_matter_id)
                    )
                item_payload = {
                    "event_id": event_id,
                    "event_item": event_item,
                }
                await upsert_meeting_item(
                    session,
                    meeting_id=meeting.id,
                    legal_item_id=linked_legal_item.id if linked_legal_item else None,
                    external_id=str(event_item.get("EventItemId"))
                    if event_item.get("EventItemId") is not None
                    else None,
                    agenda_number=event_item.get("EventItemAgendaNumber"),
                    title=event_item.get("EventItemTitle") or "Legistar agenda item",
                    disposition=event_item.get("EventItemActionName")
                    or event_item.get("EventItemPassedFlagName"),
                    source_record_id=linked_source_record.id
                    if linked_source_record
                    else event_source_record.id,
                    content_hash=content_hash(item_payload),
                )
                counts["meeting_items"] += 1

                if linked_legal_item is not None:
                    agenda_url = event.get("EventAgendaFile") or event.get("EventInSiteURL")
                    document_source_url = (
                        f"{agenda_url}#event-item-{event_item.get('EventItemId')}"
                        if agenda_url
                        else legistar_event_url(base_url, event_id)
                    )
                    agenda_text = event_item.get("EventItemTitle") or "Legistar agenda item"
                    agenda_document = await upsert_document(
                        session,
                        legal_item_id=linked_legal_item.id,
                        source_record_id=linked_source_record.id
                        if linked_source_record
                        else event_source_record.id,
                        document_kind="agenda_item",
                        title=(
                            f"Agenda item {event_item.get('EventItemAgendaNumber') or ''}".strip()
                        ),
                        version=event_item.get("EventItemVersion"),
                        legal_status="agenda",
                        published_at=parse_legistar_datetime(
                            event.get("EventAgendaLastPublishedUTC")
                        ),
                        effective_at=None,
                        source_url=document_source_url,
                        full_text=agenda_text,
                        extraction_status="not_needed",
                        content_hash=content_hash(item_payload),
                    )
                    counts["documents"] += 1

                    chunk_payload = {
                        "document_id": str(agenda_document.id),
                        "event_id": event_id,
                        "event_item_id": event_item.get("EventItemId"),
                        "text": agenda_text,
                    }
                    await upsert_document_chunk(
                        session,
                        document_id=agenda_document.id,
                        chunk_index=0,
                        heading_path=[event.get("EventBodyName", "").strip() or "Meeting agenda"],
                        section_identifier=event_item.get("EventItemAgendaNumber"),
                        text=agenda_text,
                        token_count=len(str(agenda_text).split()),
                        metadata={
                            "jurisdiction": fixture.jurisdiction.name,
                            "legal_status": "agenda",
                            "document_kind": "agenda_item",
                            "source_url": document_source_url,
                            "meeting_id": event_id,
                            "event_item_id": event_item.get("EventItemId"),
                            "agenda_number": event_item.get("EventItemAgendaNumber"),
                        },
                        content_hash=content_hash(chunk_payload),
                    )

    if commit:
        await session.commit()

    return LegistarIngestionResult(
        samples_seen=len(snapshots),
        source_records_upserted=counts["source_records"],
        legal_items_upserted=counts["legal_items"],
        item_actions_upserted=counts["item_actions"],
        documents_upserted=counts["documents"],
        meetings_upserted=counts["meetings"],
        meeting_items_upserted=counts["meeting_items"],
    )


async def ingest_legistar_fixtures(
    session: AsyncSession, fixture_dir: Path | None = None, commit: bool = True
) -> LegistarIngestionResult:
    """Ingest the saved Legistar sample JSONs from data/fixtures/legistar."""
    return await ingest_legistar_snapshots(
        session, load_legistar_fixtures(fixture_dir), commit=commit
    )


async def ingest_legistar_live(
    session: AsyncSession,
    *,
    base_url: str,
    recent_matter_limit: int = 300,
    event_limit: int = 25,
    min_matters: int = 75,
    max_matters: int = 125,
    commit: bool = True,
) -> tuple[LegistarFetchResult, LegistarIngestionResult]:
    """Fetch a controlled snapshot from the Legistar API and ingest it directly."""
    fetch_result = await fetch_legistar_snapshot(
        base_url=base_url,
        recent_matter_limit=recent_matter_limit,
        event_limit=event_limit,
        min_matters=min_matters,
        max_matters=max_matters,
    )
    ingestion = await ingest_legistar_snapshots(session, [fetch_result.snapshot], commit=commit)
    return fetch_result, ingestion


def fixtures_to_json_debug(fixtures: list[LegistarFixture]) -> str:
    return json.dumps([fixture.model_dump(mode="json") for fixture in fixtures], indent=2)
