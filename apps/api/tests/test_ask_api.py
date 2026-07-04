from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.ingestion.current_code import ingest_current_code_fixtures
from app.ingestion.legistar import ingest_legistar_fixtures
from app.schemas.ask import ModelAnswer
from app.services import ask as ask_service
from app.services.ask import answer_question


async def test_ask_structured_response_validates_citations(
    db_session: AsyncSession, monkeypatch
) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)
    await ingest_legistar_fixtures(db_session, commit=False)

    async def fake_call_ollama(question, context, settings):
        return ModelAnswer(
            answer="Austin source records discuss short-term rentals.",
            summary="The answer is grounded in the retrieved current-law context.",
            citation_ids=[str(context[0].chunk_id), "00000000-0000-0000-0000-000000000000"],
            caveats=[],
            confidence="high",
        )

    monkeypatch.setattr(ask_service, "call_ollama", fake_call_ollama)

    response = await answer_question(
        db_session,
        "What current Austin rules apply to short-term rentals?",
        Settings(AI_PROVIDER="ollama", ASK_AI_PROVIDER="ollama"),
        commit=False,
    )

    assert response.answer
    assert response.not_legal_advice is True
    assert response.model_provider == "ollama"
    assert response.citations
    assert {citation.citation_id for citation in response.citations} == {
        response.citations[0].citation_id
    }
    assert response.statuses
    assert {status.label for status in response.statuses} == {"effective"}
    assert any("omitted" in caveat for caveat in response.caveats)


async def test_ask_uses_extractive_fallback_when_ollama_fails(
    db_session: AsyncSession, monkeypatch
) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)

    async def fake_call_ollama(question, context, settings):
        raise RuntimeError("ollama unavailable")

    monkeypatch.setattr(ask_service, "call_ollama", fake_call_ollama)

    response = await answer_question(
        db_session,
        "Is the short-term rental rule currently in effect?",
        Settings(AI_PROVIDER="ollama", ASK_AI_PROVIDER="ollama"),
        commit=False,
    )

    assert response.model_provider == "extractive"
    assert response.citations
    assert response.confidence in {"medium", "low"}
    assert any("Ollama" in caveat for caveat in response.caveats)
