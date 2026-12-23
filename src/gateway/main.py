import asyncio
import logging
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from gateway.sse import sse_event
from gateway.upstream import stream_upstream

logging.basicConfig()
logger = logging.getLogger("gateway")
logger.setLevel(logging.INFO)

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
    started = time.perf_counter()
    ttft_ms = None
    tokens = 0
    outcome = "provider_cut_stream"
    try:
        async for event in stream_upstream(client, n_tokens):
            if event.name == "message":
                tokens += 1
                if ttft_ms is None:
                    ttft_ms = round((time.perf_counter() - started) * 1000)
            elif event.name == "done":
                outcome = "ok"
            name = None if event.name == "message" else event.name
            yield sse_event(event.data, event=name)
    except (asyncio.CancelledError, GeneratorExit):
        outcome = "client_disconnected"
        raise
    except httpx.TimeoutException:
        outcome = "provider_timeout"
    except httpx.ConnectError:
        outcome = "provider_unreachable"
    except httpx.HTTPStatusError:
        outcome = "provider_error_status"
    except httpx.HTTPError:
        outcome = "provider_cut_stream"
    finally:
        logger.info("chat outcome=%s ttft_ms=%s tokens=%d", outcome, ttft_ms, tokens)
    if outcome != "ok":
        yield sse_event({"code": outcome}, event="error")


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
