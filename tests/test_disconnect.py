import asyncio

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from gateway.main import app as gateway_app
from gateway.main import relay
from gateway.sse import sse_event


@pytest.mark.parametrize("silent", [False, True])
async def test_client_disconnect_stops_the_provider(
    run_server, monkeypatch, caplog, silent
):
    started = asyncio.Event()
    stopped = asyncio.Event()
    provider = FastAPI()

    async def endless():
        started.set()
        try:
            while True:
                if not silent:
                    yield sse_event({"token": "a"})
                await asyncio.sleep(0.01)
        finally:
            stopped.set()

    @provider.get("/v1/stream")
    async def stream():
        return StreamingResponse(endless(), media_type="text/event-stream")

    monkeypatch.setattr("gateway.main.PROVIDER_URL", await run_server(provider))
    gateway_url = await run_server(gateway_app)

    async with (
        httpx.AsyncClient(base_url=gateway_url) as user,
        user.stream("POST", "/v1/chat", json={"message": "hi"}) as response,
    ):
        await started.wait()
        if not silent:
            await anext(response.aiter_lines())

    await asyncio.wait_for(stopped.wait(), timeout=2)
    assert "outcome=client_disconnected" in caplog.text


async def test_ttft_is_the_wait_for_the_first_token(caplog):
    async def body():
        await asyncio.sleep(0.05)
        yield b'data: {"token": "Haan,"}\n\n'
        await asyncio.sleep(0.3)
        yield b'data: {"token": " main"}\n\n'
        yield b'event: done\ndata: {"n_tokens": 2}\n\n'

    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=body()))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://provider"
    ) as client:
        [e async for e in relay(client, n_tokens=2)]

    [record] = [r for r in caplog.records if r.name == "gateway"]
    outcome, ttft_ms, tokens = record.args
    assert outcome == "ok"
    assert 45 <= ttft_ms < 300
    assert tokens == 2
