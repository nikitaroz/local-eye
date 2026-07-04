from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_service_metadata() -> None:
    client = TestClient(create_app())
    response = client.get("/health", headers={"x-request-id": "test-request"})

    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "austin-civic-radar-api"
    assert body["status"] in {"ok", "degraded"}
    assert body["request_id"] == "test-request"
    assert response.headers["x-request-id"] == "test-request"
