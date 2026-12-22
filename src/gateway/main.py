import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from gateway.sse import sse_event
from gateway.upstream import stream_upstream

PROVIDER_URL = os.environ.get("PROVIDER_URL", "http://127.0.0.1:8001")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with httpx.AsyncClient(base_url=PROVIDER_URL) as client:
        app.state.upstream = client
        yield


app = FastAPI(title="gateway", lifespan=lifespan)


class ChatRequest(BaseModel):
    message: str
    n_tokens: int = Field(default=50, ge=1, le=1000)


def get_upstream(request: Request) -> httpx.AsyncClient:
    return request.app.state.upstream


async def relay(client: httpx.AsyncClient, n_tokens: int) -> AsyncIterator[str]:
    finished = False
    code = "provider_cut_stream"
    try:
        async for event in stream_upstream(client, n_tokens):
            finished = event.name == "done"
            name = None if event.name == "message" else event.name
            yield sse_event(event.data, event=name)
    except httpx.TimeoutException:
        code = "provider_timeout"
    except httpx.ConnectError:
        code = "provider_unreachable"
    except httpx.HTTPStatusError:
        code = "provider_error_status"
    except httpx.HTTPError:
        code = "provider_cut_stream"
    if not finished:
        yield sse_event({"code": code}, event="error")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/chat")
async def chat(
    body: ChatRequest,
    upstream: Annotated[httpx.AsyncClient, Depends(get_upstream)],
) -> StreamingResponse:
    return StreamingResponse(
        relay(upstream, body.n_tokens), media_type="text/event-stream"
    )
