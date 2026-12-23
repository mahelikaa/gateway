import asyncio

import pytest_asyncio
import uvicorn
from httpx import ASGITransport, AsyncClient

from gateway.main import app


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as c:
        yield c


@pytest_asyncio.fixture
async def run_server():
    running = []

    async def run(app):
        server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="critical"))
        running.append((server, asyncio.create_task(server.serve())))
        while not server.started:
            await asyncio.sleep(0.01)
        port = server.servers[0].sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{port}"

    yield run

    for server, task in reversed(running):
        server.should_exit = True
        server.force_exit = True
        await task
