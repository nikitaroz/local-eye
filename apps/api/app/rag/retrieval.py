import time
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Select, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentChunk, Jurisdiction, LegalItem, RetrievalDebugRun
from app.rag.embeddings import deterministic_embedding, vector_literal


@dataclass(frozen=True)
class QueryFilters:
    statuses: list[str]
    document_kinds: list[str]
    topic_terms: list[str]


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: UUID
    document_id: UUID
    chunk_index: int
    score: float
    source: str
    title: str
    document_kind: str
    legal_status: str
    jurisdiction: str
    section_identifier: str | None
    source_url: str
    text: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class RetrievalResult:
    request_id: str
    filters: QueryFilters
    lexical_results: list[RetrievalHit]
    vector_results: list[RetrievalHit]
    fused_results: list[RetrievalHit]
    selected_context: list[RetrievalHit]
    timings_ms: dict[str, float]


CURRENT_TERMS = ("current", "in effect", "codified", "law now", "currently effective")
PROPOSED_TERMS = ("considering", "proposed", "proposal", "upcoming", "hearing", "vote")
TOPIC_TERMS = (
    "short-term rental",
    "str",
    "zoning",
    "housing",
    "development",
    "residential",
    "accessory dwelling",
    "adu",
    "site plan",
    "pud",
)


def parse_query_filters(question: str) -> QueryFilters:
    normalized = question.lower()
    wants_current = any(term in normalized for term in CURRENT_TERMS)
    wants_proposed = any(term in normalized for term in PROPOSED_TERMS)

    statuses: list[str] = []
    document_kinds: list[str] = []
    if wants_current and not wants_proposed:
        statuses = ["effective"]
        document_kinds = ["current_code"]
    elif wants_proposed and not wants_current:
        statuses = ["proposed", "agenda", "passed_not_effective"]
        document_kinds = [
            "agenda_item",
            "proposed_ordinance",
            "staff_report",
            "supporting_attachment",
        ]

    topic_terms = [term for term in TOPIC_TERMS if term in normalized]
    if "short-term rental" in normalized and "short-term rentals" not in topic_terms:
        topic_terms.append("short-term rentals")
    return QueryFilters(statuses=statuses, document_kinds=document_kinds, topic_terms=topic_terms)


def apply_filters(stmt: Select[tuple[Any, ...]], filters: QueryFilters) -> Select[tuple[Any, ...]]:
    if filters.statuses:
        stmt = stmt.where(Document.legal_status.in_(filters.statuses))
    if filters.document_kinds:
        stmt = stmt.where(Document.document_kind.in_(filters.document_kinds))
    return stmt


def hit_from_row(row: Any, score: float, source: str) -> RetrievalHit:
    chunk, document, _item, jurisdiction = row
    return RetrievalHit(
        chunk_id=chunk.id,
        document_id=document.id,
        chunk_index=chunk.chunk_index,
        score=score,
        source=source,
        title=document.title,
        document_kind=document.document_kind,
        legal_status=document.legal_status,
        jurisdiction=jurisdiction.name,
        section_identifier=chunk.section_identifier,
        source_url=document.source_url,
        text=chunk.text,
        metadata=chunk.metadata_,
    )


def base_chunk_select() -> Select[tuple[DocumentChunk, Document, LegalItem, Jurisdiction]]:
    return (
        select(DocumentChunk, Document, LegalItem, Jurisdiction)
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(LegalItem, LegalItem.id == Document.legal_item_id)
        .join(Jurisdiction, Jurisdiction.id == LegalItem.jurisdiction_id)
    )


async def lexical_search(
    session: AsyncSession, question: str, filters: QueryFilters, limit: int = 30
) -> list[RetrievalHit]:
    query_text = " ".join(filters.topic_terms) if filters.topic_terms else question
    rank_expr = func.ts_rank_cd(
        DocumentChunk.search_vector, func.websearch_to_tsquery("english", query_text)
    )
    stmt = base_chunk_select().where(
        DocumentChunk.search_vector.op("@@")(func.websearch_to_tsquery("english", query_text))
    )
    stmt = apply_filters(stmt, filters).order_by(rank_expr.desc()).limit(limit)

    rows = (await session.execute(stmt)).all()
    hits: list[RetrievalHit] = []
    for index, row in enumerate(rows):
        hits.append(hit_from_row(row, score=float(limit - index), source="lexical"))
    return hits


async def vector_search(
    session: AsyncSession, question: str, filters: QueryFilters, limit: int = 30
) -> list[RetrievalHit]:
    vector = vector_literal(deterministic_embedding(question))
    distance_expr = text(f"document_chunks.embedding <=> '{vector}'::vector")
    stmt = base_chunk_select().where(DocumentChunk.embedding.is_not(None))
    stmt = apply_filters(stmt, filters).order_by(distance_expr).limit(limit)

    rows = (await session.execute(stmt)).all()
    hits: list[RetrievalHit] = []
    for index, row in enumerate(rows):
        hits.append(hit_from_row(row, score=float(limit - index), source="vector"))
    return hits


def reciprocal_rank_fusion(
    lexical_results: list[RetrievalHit], vector_results: list[RetrievalHit], k: int = 60
) -> list[RetrievalHit]:
    scores: dict[UUID, float] = {}
    representatives: dict[UUID, RetrievalHit] = {}
    for result_set in [lexical_results, vector_results]:
        for rank, hit in enumerate(result_set, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + (1.0 / (k + rank))
            representatives.setdefault(hit.chunk_id, hit)

    fused = []
    for chunk_id, score in scores.items():
        hit = representatives[chunk_id]
        fused.append(RetrievalHit(**{**hit.__dict__, "score": score, "source": "fused"}))
    return sorted(fused, key=lambda hit: hit.score, reverse=True)


def dedupe_hits(hits: list[RetrievalHit]) -> list[RetrievalHit]:
    seen: set[tuple[UUID, str | None, str]] = set()
    deduped: list[RetrievalHit] = []
    for hit in hits:
        key = (hit.document_id, hit.section_identifier, hit.text)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(hit)
    return deduped


async def expand_adjacent_chunks(
    session: AsyncSession, hits: list[RetrievalHit], max_context: int = 12
) -> list[RetrievalHit]:
    selected_by_id: dict[UUID, RetrievalHit] = {hit.chunk_id: hit for hit in hits[:max_context]}
    for hit in hits[: max_context // 2]:
        stmt = (
            base_chunk_select()
            .where(
                DocumentChunk.document_id == hit.document_id,
                DocumentChunk.chunk_index.in_([hit.chunk_index - 1, hit.chunk_index + 1]),
            )
            .order_by(DocumentChunk.chunk_index.asc())
        )
        rows = (await session.execute(stmt)).all()
        for row in rows:
            adjacent = hit_from_row(row, score=hit.score * 0.75, source="adjacent")
            selected_by_id.setdefault(adjacent.chunk_id, adjacent)
            if len(selected_by_id) >= max_context:
                break
        if len(selected_by_id) >= max_context:
            break
    return sorted(selected_by_id.values(), key=lambda item: item.score, reverse=True)


def hit_to_debug(hit: RetrievalHit) -> dict[str, Any]:
    return {
        "chunk_id": str(hit.chunk_id),
        "document_id": str(hit.document_id),
        "score": hit.score,
        "source": hit.source,
        "title": hit.title,
        "document_kind": hit.document_kind,
        "legal_status": hit.legal_status,
        "jurisdiction": hit.jurisdiction,
        "section_identifier": hit.section_identifier,
        "source_url": hit.source_url,
        "excerpt": hit.text[:500],
    }


async def retrieve_context(
    session: AsyncSession, question: str, request_id: str | None = None, commit: bool = True
) -> RetrievalResult:
    request_id = request_id or str(uuid4())
    timings: dict[str, float] = {}
    filters = parse_query_filters(question)

    started = time.perf_counter()
    lexical_results = await lexical_search(session, question, filters)
    timings["lexical_ms"] = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    vector_results = await vector_search(session, question, filters)
    timings["vector_ms"] = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    fused_results = dedupe_hits(reciprocal_rank_fusion(lexical_results, vector_results))
    selected_context = await expand_adjacent_chunks(session, fused_results)
    timings["fusion_and_expansion_ms"] = (time.perf_counter() - started) * 1000

    debug = RetrievalDebugRun(
        request_id=request_id,
        question=question,
        filters={
            "statuses": filters.statuses,
            "document_kinds": filters.document_kinds,
            "topic_terms": filters.topic_terms,
        },
        lexical_results=[hit_to_debug(hit) for hit in lexical_results],
        vector_results=[hit_to_debug(hit) for hit in vector_results],
        fused_results=[hit_to_debug(hit) for hit in fused_results],
        selected_context=[hit_to_debug(hit) for hit in selected_context],
        timings_ms=timings,
    )
    await session.merge(debug)
    if commit:
        await session.commit()
    else:
        await session.flush()

    return RetrievalResult(
        request_id=request_id,
        filters=filters,
        lexical_results=lexical_results,
        vector_results=vector_results,
        fused_results=fused_results,
        selected_context=selected_context,
        timings_ms=timings,
    )
