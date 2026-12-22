import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from gateway.main import app, get_upstream
from gateway.provider_app import app as provider_app


@pytest_asyncio.fixture
async def upstream():
    transport = ASGITransport(app=provider_app)
    async with AsyncClient(transport=transport, base_url="http://provider") as c:
        app.dependency_overrides[get_upstream] = lambda: c
        yield c
        app.dependency_overrides.clear()


async def test_chat_relays_the_provider_stream(client, upstream):
    response = await client.post("/v1/chat", json={"message": "hi", "n_tokens": 2})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.text == (
        'data: {"token": "Haan,"}\n\n'
        'data: {"token": " main"}\n\n'
        'event: done\ndata: {"n_tokens": 2}\n\n'
    )


async def test_chat_rejects_zero_tokens(client, upstream):
    response = await client.post("/v1/chat", json={"message": "hi", "n_tokens": 0})

    assert response.status_code == 422
