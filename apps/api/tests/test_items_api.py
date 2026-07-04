from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.ingestion.current_code import ingest_current_code_fixtures
from app.ingestion.legistar import ingest_legistar_fixtures
from app.main import create_app


async def test_items_api_lists_and_returns_current_code_details(db_session: AsyncSession) -> None:
    await ingest_current_code_fixtures(db_session, commit=False)
    await ingest_legistar_fixtures(db_session, commit=False)

    async def override_get_session() -> AsyncSession:
        return db_session

    app = create_app()
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        list_response = await client.get("/items")

        assert list_response.status_code == 200
        items = list_response.json()["items"]
        assert len(items) >= 4
        assert {item["normalized_status"] for item in items} >= {"effective", "proposed"}

        proposed = [item for item in items if item["normalized_status"] == "proposed"]
        assert proposed
        assert proposed[0]["item_kind"] == "municipal_matter"

        current_code_item = next(item for item in items if item["item_kind"] == "code_section")
        detail_response = await client.get(f"/items/{current_code_item['id']}")

        assert detail_response.status_code == 200
        detail = detail_response.json()
        assert detail["jurisdiction"] == "City of Austin"
        assert detail["normalized_status"] == "effective"
        assert detail["documents"]
        assert detail["documents"][0]["document_kind"] == "current_code"
        assert detail["documents"][0]["chunks"]
