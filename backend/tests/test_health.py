import asyncio

import httpx

from app.main import app

def get(path: str) -> httpx.Response:
    async def request() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get(path)

    return asyncio.run(request())


def test_liveness_without_external_services():
    response = get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"service": "repomind-api", "status": "ok"}


def test_documented_health_contract():
    schema = get("/api/openapi.json").json()
    assert "/api/v1/health" in schema["paths"]
    assert get("/api/docs").status_code == 200
