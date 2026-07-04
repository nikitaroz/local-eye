import argparse
import asyncio

from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.ingestion.attachments import backfill_attachment_text
from app.ingestion.current_code import ingest_current_code_fixtures
from app.ingestion.legistar import (
    fetch_legistar_snapshot,
    ingest_legistar_fixtures,
    ingest_legistar_live,
    save_legistar_sample,
)
from app.rag.retrieval import retrieve_context
from app.services.ask import answer_question


async def ingest_current_code_command() -> None:
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        result = await ingest_current_code_fixtures(session)
    print(
        "current-code sources ingested: "
        f"samples={result.samples_seen} "
        f"source_records={result.source_records_upserted} "
        f"legal_items={result.legal_items_upserted} "
        f"documents={result.documents_upserted} "
        f"chunks={result.chunks_upserted}"
    )


async def ingest_legistar_samples_command() -> None:
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        result = await ingest_legistar_fixtures(session)
    print(
        "legistar samples ingested: "
        f"samples={result.samples_seen} "
        f"source_records={result.source_records_upserted} "
        f"legal_items={result.legal_items_upserted} "
        f"item_actions={result.item_actions_upserted} "
        f"documents={result.documents_upserted} "
        f"meetings={result.meetings_upserted} "
        f"meeting_items={result.meeting_items_upserted}"
    )


async def save_legistar_sample_command(
    recent_matter_limit: int,
    event_limit: int,
    min_matters: int,
    max_matters: int,
) -> None:
    fetch_result = await fetch_legistar_snapshot(
        base_url=get_settings().legistar_base_url,
        recent_matter_limit=recent_matter_limit,
        event_limit=event_limit,
        min_matters=min_matters,
        max_matters=max_matters,
    )
    path = save_legistar_sample(fetch_result.snapshot)
    print(
        "legistar sample saved: "
        f"path={path} "
        f"matters_seen={fetch_result.matters_seen} "
        f"event_items_seen={fetch_result.event_items_seen} "
        f"matters_selected={fetch_result.matters_selected} "
        f"events_selected={fetch_result.events_selected}"
    )


async def ingest_legistar_live_command(
    recent_matter_limit: int,
    event_limit: int,
    min_matters: int,
    max_matters: int,
) -> None:
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        fetch_result, ingestion = await ingest_legistar_live(
            session,
            base_url=get_settings().legistar_base_url,
            recent_matter_limit=recent_matter_limit,
            event_limit=event_limit,
            min_matters=min_matters,
            max_matters=max_matters,
        )
    print(
        "legistar live ingested: "
        f"matters_seen={fetch_result.matters_seen} "
        f"matters_selected={fetch_result.matters_selected} "
        f"events_selected={fetch_result.events_selected} "
        f"source_records={ingestion.source_records_upserted} "
        f"legal_items={ingestion.legal_items_upserted} "
        f"item_actions={ingestion.item_actions_upserted} "
        f"documents={ingestion.documents_upserted} "
        f"meetings={ingestion.meetings_upserted} "
        f"meeting_items={ingestion.meeting_items_upserted}"
    )


async def extract_attachments_command(
    limit: int, max_mb: int, retry_failed: bool, reprocess_extracted: bool
) -> None:
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        result = await backfill_attachment_text(
            session,
            limit=limit,
            max_bytes=max_mb * 1_000_000,
            retry_failed=retry_failed,
            reprocess_extracted=reprocess_extracted,
        )
    print(
        "attachments extracted: "
        f"candidates={result.candidates_seen} "
        f"downloaded={result.downloaded} "
        f"extracted={result.extracted} "
        f"skipped={result.skipped} "
        f"failed={result.failed} "
        f"chunks={result.chunks_upserted}"
    )


async def retrieval_smoke_command(question: str) -> None:
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        result = await retrieve_context(session, question)
    print(f"retrieval smoke request_id={result.request_id}")
    print(
        "filters: "
        f"statuses={result.filters.statuses} "
        f"document_kinds={result.filters.document_kinds} "
        f"topics={result.filters.topic_terms}"
    )
    print(
        "results: "
        f"lexical={len(result.lexical_results)} "
        f"vector={len(result.vector_results)} "
        f"selected={len(result.selected_context)}"
    )
    for index, hit in enumerate(result.selected_context[:5], start=1):
        print(
            f"{index}. {hit.legal_status} | {hit.document_kind} | "
            f"{hit.title} | {hit.section_identifier}"
        )


async def ask_smoke_command(question: str) -> None:
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        response = await answer_question(session, question, get_settings())
    print(f"ask smoke request_id={response.request_id}")
    print(f"provider={response.model_provider} model={response.model_name}")
    print(f"confidence={response.confidence}")
    print(f"summary={response.summary}")
    print(f"answer={response.answer}")
    print(f"citations={len(response.citations)}")
    for index, citation in enumerate(response.citations[:5], start=1):
        print(f"{index}. {citation.title} | {citation.section} | {citation.citation_id}")


def add_legistar_fetch_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--recent-matter-limit", type=int, default=300)
    parser.add_argument("--event-limit", type=int, default=25)
    parser.add_argument("--min-matters", type=int, default=75)
    parser.add_argument("--max-matters", type=int, default=125)


def main() -> None:
    parser = argparse.ArgumentParser(prog="austin-civic-radar")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("ingest-current-code")
    subparsers.add_parser("ingest-legistar-samples")
    save_parser = subparsers.add_parser("save-legistar-sample")
    add_legistar_fetch_arguments(save_parser)
    live_parser = subparsers.add_parser("ingest-legistar-live")
    add_legistar_fetch_arguments(live_parser)
    extract_parser = subparsers.add_parser("extract-attachments")
    extract_parser.add_argument("--limit", type=int, default=25)
    extract_parser.add_argument("--max-mb", type=int, default=15)
    extract_parser.add_argument("--retry-failed", action="store_true")
    extract_parser.add_argument("--reprocess-extracted", action="store_true")
    retrieval_parser = subparsers.add_parser("retrieval-smoke")
    retrieval_parser.add_argument(
        "question",
        nargs="?",
        default="What current Austin rules apply to short-term rentals?",
    )
    ask_parser = subparsers.add_parser("ask-smoke")
    ask_parser.add_argument(
        "question",
        nargs="?",
        default="What current Austin rules apply to short-term rentals?",
    )
    args = parser.parse_args()

    if args.command == "ingest-current-code":
        asyncio.run(ingest_current_code_command())
    elif args.command == "ingest-legistar-samples":
        asyncio.run(ingest_legistar_samples_command())
    elif args.command == "save-legistar-sample":
        asyncio.run(
            save_legistar_sample_command(
                recent_matter_limit=args.recent_matter_limit,
                event_limit=args.event_limit,
                min_matters=args.min_matters,
                max_matters=args.max_matters,
            )
        )
    elif args.command == "ingest-legistar-live":
        asyncio.run(
            ingest_legistar_live_command(
                recent_matter_limit=args.recent_matter_limit,
                event_limit=args.event_limit,
                min_matters=args.min_matters,
                max_matters=args.max_matters,
            )
        )
    elif args.command == "extract-attachments":
        asyncio.run(
            extract_attachments_command(
                limit=args.limit,
                max_mb=args.max_mb,
                retry_failed=args.retry_failed,
                reprocess_extracted=args.reprocess_extracted,
            )
        )
    elif args.command == "retrieval-smoke":
        asyncio.run(retrieval_smoke_command(args.question))
    elif args.command == "ask-smoke":
        asyncio.run(ask_smoke_command(args.question))


if __name__ == "__main__":
    main()
