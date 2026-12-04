from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from gateway.mock_provider import stream_reply
from gateway.sse import sse_event

app = FastAPI(title="mock-provider")


async def events(n_tokens: int) -> AsyncIterator[str]:
    async for token in stream_reply(n_tokens):
        yield sse_event({"token": token})
    yield sse_event({"n_tokens": n_tokens}, event="done")


@app.get("/v1/stream")
async def stream(n_tokens: int = 50) -> StreamingResponse:
    return StreamingResponse(events(n_tokens), media_type="text/event-stream")
