from httpx import ASGITransport, AsyncClient

from gateway.provider_app import app


async def test_streams_tokens_then_done():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/stream", params={"n_tokens": 3})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.text == (
        'data: {"token": "Haan,"}\n\n'
        'data: {"token": " main"}\n\n'
        'data: {"token": " sun"}\n\n'
        'event: done\ndata: {"n_tokens": 3}\n\n'
    )
