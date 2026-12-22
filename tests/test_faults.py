import asyncio

import httpx
import pytest
import pytest_asyncio
import uvicorn

from gateway.main import relay
from gateway.provider_app import app as provider_app


@pytest_asyncio.fixture
async def provider_url():
    config = uvicorn.Config(provider_app, port=0, log_level="critical")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    server.force_exit = True
    await task


@pytest.mark.parametrize(
    ("fault", "tokens_before", "code"),
    [
        ("slow_start", 0, "provider_timeout"),
        ("stall", 3, "provider_timeout"),
        ("error_status", 0, "provider_error_status"),
        ("cut_stream", 3, "provider_cut_stream"),
    ],
)
async def test_fault_becomes_an_error_event(provider_url, fault, tokens_before, code):
    async with httpx.AsyncClient(
        base_url=provider_url, params={"fault": fault}, timeout=1.0
    ) as client:
        sent = [e async for e in relay(client, n_tokens=10)]

    assert len(sent) == tokens_before + 1
    assert sent[-1] == f'event: error\ndata: {{"code": "{code}"}}\n\n'


async def test_healthy_stream_has_no_error_event(provider_url):
    async with httpx.AsyncClient(base_url=provider_url) as client:
        sent = [e async for e in relay(client, n_tokens=5)]

    assert len(sent) == 6
    assert sent[-1] == 'event: done\ndata: {"n_tokens": 5}\n\n'


async def test_unreachable_provider_becomes_an_error_event():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:1") as client:
        sent = [e async for e in relay(client, n_tokens=5)]

    assert sent == ['event: error\ndata: {"code": "provider_unreachable"}\n\n']


async def test_stream_that_ends_without_done_is_an_error():
    def handler(request):
        return httpx.Response(200, content=b'data: {"token": "Haan,"}\n\n')

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://provider"
    ) as client:
        sent = [e async for e in relay(client, n_tokens=5)]

    assert sent == [
        'data: {"token": "Haan,"}\n\n',
        'event: error\ndata: {"code": "provider_cut_stream"}\n\n',
    ]
