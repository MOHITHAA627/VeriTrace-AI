import asyncio

import httpx

from backend.main import app


def get_health(**kwargs):
    async def request():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/health", **kwargs)

    return asyncio.run(request())


def test_health():
    response = get_health()
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_development_origin():
    origin = "http://127.0.0.1:5173"
    response = get_health(headers={"Origin": origin})
    assert response.headers["access-control-allow-origin"] == origin


def test_unknown_origin():
    response = get_health(headers={"Origin": "https://unknown.invalid"})
    assert "access-control-allow-origin" not in response.headers
