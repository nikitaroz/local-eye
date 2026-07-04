from pathlib import Path

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.ingestion.legistar import ingest_legistar_fixtures
from app.main import create_app


def stable_sample_fixture_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "data" / "fixtures" / "legistar_sample_only"


async def test_meetings_api_lists_fixture_meeting(db_session: AsyncSession) -> None:
    await ingest_legistar_fixtures(db_session, stable_sample_fixture_dir(), commit=False)

    async def override_get_session() -> AsyncSession:
        return db_session

    app = create_app()
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(
            "/meetings/upcoming?from_date=2026-01-01T00:00:00-06:00&limit=50"
        )

    assert response.status_code == 200
    meetings = response.json()["meetings"]
    meeting = next(meeting for meeting in meetings if meeting["external_id"] == "4073")
    assert meeting["body_name"] == "City Council"
    agenda_item = next(item for item in meeting["items"] if item["agenda_number"] == "111.")
    assert agenda_item["legal_item_id"] is not None
