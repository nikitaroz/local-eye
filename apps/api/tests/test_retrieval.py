from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.current_code import ingest_current_code_fixtures
from app.ingestion.legistar import ingest_legistar_fixtures
from app.models import DocumentChunk, RetrievalDebugRun
from app.rag.retrieval import (
    parse_query_filters,
    reciprocal_rank_fusion,
    retrieve_context,
)


def test_parse_query_filters_distinguishes_current_and_proposed() -> None:
    current = parse_query_filters("Is the short-term rental rule currently in effect?")
    proposed = parse_query_filters("What zoning proposal is Austin considering for a vote?")

    assert current.statuses == ["effective"]
    assert current.document_kinds == ["current_code"]
    assert proposed.statuses == ["proposed", "agenda", "passed_not_effective"]
    assert "agenda_item" in proposed.document_kinds


async def test_retrieval_finds_current_law_without_proposed_material(
    db_session: AsyncSession,
) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)
    await ingest_legistar_fixtures(db_session, commit=False)

    result = await retrieve_context(
        db_session,
        "What current Austin rules apply to short-term rentals?",
        request_id="test-current",
        commit=False,
    )

    assert result.filters.statuses == ["effective"]
    assert result.lexical_results
    assert result.vector_results
    assert result.selected_context
    assert {hit.legal_status for hit in result.selected_context} == {"effective"}
    assert any("Short-Term Rental" in hit.title for hit in result.selected_context)

    debug = await db_session.get(RetrievalDebugRun, "test-current")
    assert debug is not None
    assert debug.filters["statuses"] == ["effective"]
    assert debug.selected_context


async def test_retrieval_finds_agenda_material_without_current_law(
    db_session: AsyncSession,
) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)
    await ingest_legistar_fixtures(db_session, commit=False)

    result = await retrieve_context(
        db_session,
        "What zoning matter is Austin considering for an upcoming vote?",
        request_id="test-proposed",
        commit=False,
    )

    assert result.filters.statuses == ["proposed", "agenda", "passed_not_effective"]
    assert result.selected_context
    assert {hit.legal_status for hit in result.selected_context} <= {
        "proposed",
        "agenda",
        "passed_not_effective",
    }
    assert any(hit.document_kind == "agenda_item" for hit in result.selected_context)
    assert any("Title 25" in hit.text for hit in result.selected_context)


async def test_document_chunks_store_search_vectors_and_embeddings(
    db_session: AsyncSession,
) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)

    chunk = (await db_session.scalars(select(DocumentChunk).limit(1))).one()
    assert chunk.search_vector is not None
    assert chunk.embedding is not None


async def test_rank_fusion_deduplicates_scores(db_session: AsyncSession) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)
    result = await retrieve_context(
        db_session, "short-term rental current rule", request_id="test-rrf", commit=False
    )

    fused = reciprocal_rank_fusion(result.lexical_results[:1], result.vector_results[:1])

    assert fused
    assert fused[0].score > 0
