import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.ingestion.current_code import ingest_current_code_fixtures
from app.ingestion.legistar import ingest_legistar_fixtures
from app.main import create_app
from app.services.personalization import clear_digest_cache


@pytest.fixture(autouse=True)
def fresh_digest_cache() -> None:
    clear_digest_cache()


def test_digest_prompt_truncates_long_source_titles() -> None:
    from app.schemas.personalization import PersonalizationPreferences, PersonalizedSummarySource
    from app.services.personalization import build_digest_prompt

    long_title = "Conduct a public hearing and consider an ordinance " * 40
    sources = [
        PersonalizedSummarySource(
            id=f"item-{index}",
            title=long_title,
            identifier=f"26-{index}",
            status="proposed",
            item_kind="municipal_matter",
            jurisdiction="City of Austin",
            source_url=None,
            relevant_date=None,
            excerpt="excerpt",
        )
        for index in range(5)
    ]
    prompt = build_digest_prompt(sources, PersonalizationPreferences(topics=["zoning"]))

    assert long_title not in prompt
    # Each source row stays small so local generation remains fast.
    assert len(prompt) < 2200


async def test_personalized_summary_uses_recent_sources_without_rag(
    db_session: AsyncSession,
) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)
    await ingest_legistar_fixtures(db_session, commit=False)

    async def override_get_session() -> AsyncSession:
        return db_session

    app = create_app()
    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_settings] = lambda: Settings(AI_PROVIDER="extractive")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/personalized-summary",
            json={
                "preferences": {
                    "topics": ["zoning", "housing"],
                    "audience": "renter",
                    "statuses": ["proposed", "effective"],
                    "days": 365,
                },
                "limit": 5,
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["not_legal_advice"] is True
    assert body["model_provider"] in {"extractive", "ollama"}
    assert body["summary"]
    assert body["sources"]
    assert len(body["sources"]) <= 5
    assert {source["status"] for source in body["sources"]} <= {"proposed", "effective"}
    assert all(source["jurisdiction"] == "City of Austin" for source in body["sources"])


async def test_personalized_summary_service_extractive_when_ai_disabled(
    db_session: AsyncSession,
) -> None:
    from app.schemas.personalization import PersonalizationPreferences
    from app.services.personalization import build_personalized_summary

    await ingest_current_code_fixtures(db_session, commit=False)
    settings = Settings(AI_PROVIDER="extractive")

    response = await build_personalized_summary(
        db_session,
        PersonalizationPreferences(
            topics=["short-term rental"],
            audience="homeowner",
            statuses=["effective"],
            days=365,
        ),
        settings,
        limit=3,
    )

    assert response.model_provider == "extractive"
    assert response.not_legal_advice is True
    assert response.sources
    assert all(source.status == "effective" for source in response.sources)
    assert any("not legal advice" in caveat.lower() for caveat in response.caveats)


async def test_personalized_summary_is_pregenerated_and_cached(
    db_session: AsyncSession,
) -> None:
    from app.schemas.personalization import PersonalizationPreferences
    from app.services.personalization import get_personalized_summary

    await ingest_current_code_fixtures(db_session, commit=False)
    settings = Settings(AI_PROVIDER="extractive")
    preferences = PersonalizationPreferences(
        topics=["housing"],
        audience="renter",
        statuses=["effective"],
        days=365,
    )

    first = await get_personalized_summary(db_session, preferences, settings, limit=3)
    second = await get_personalized_summary(db_session, preferences, settings, limit=3)

    assert first.cached is False
    assert first.generated_at is not None
    assert second.cached is True
    assert second.summary == first.summary
    assert second.generated_at == first.generated_at

    # Equivalent preferences (case, order, whitespace) reuse the same digest.
    reordered = PersonalizationPreferences(
        topics=["Housing "],
        audience="Renter",
        statuses=["effective"],
        days=365,
    )
    third = await get_personalized_summary(db_session, reordered, settings, limit=3)
    assert third.cached is True

    # Different preferences generate a fresh digest.
    different = PersonalizationPreferences(
        topics=["housing"],
        audience="renter",
        statuses=["effective"],
        days=180,
    )
    fourth = await get_personalized_summary(db_session, different, settings, limit=3)
    assert fourth.cached is False


async def test_expired_digest_cache_regenerates(db_session: AsyncSession) -> None:
    from app.schemas.personalization import PersonalizationPreferences
    from app.services.personalization import get_personalized_summary

    await ingest_current_code_fixtures(db_session, commit=False)
    settings = Settings(AI_PROVIDER="extractive", DIGEST_CACHE_TTL_SECONDS=0.0)
    preferences = PersonalizationPreferences(topics=["housing"], days=365)

    first = await get_personalized_summary(db_session, preferences, settings, limit=3)
    second = await get_personalized_summary(db_session, preferences, settings, limit=3)

    assert first.cached is False
    assert second.cached is False
