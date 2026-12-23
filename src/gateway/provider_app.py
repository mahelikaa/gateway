import asyncio
import os
from collections.abc import AsyncIterator
from enum import StrEnum

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from gateway.mock_provider import Speed, stream_reply
from gateway.sse import sse_event


class Fault(StrEnum):
    SLOW_START = "slow_start"
    STALL = "stall"
    ERROR_STATUS = "error_status"
    CUT_STREAM = "cut_stream"


HANG_S = 30.0
TOKENS_BEFORE_FAULT = 3
DEFAULT_FAULT = Fault(os.environ["FAULT"]) if "FAULT" in os.environ else None
SPEED = Speed(
    first_token_s=float(os.environ.get("FIRST_TOKEN_S", "0.4")),
    jitter=float(os.environ.get("JITTER", "0.2")),
)

app = FastAPI(title="mock-provider")


async def events(n_tokens: int, fault: Fault | None) -> AsyncIterator[str]:
    if fault == Fault.SLOW_START:
        await asyncio.sleep(HANG_S)
    sent = 0
    async for token in stream_reply(n_tokens, SPEED):
        if sent == TOKENS_BEFORE_FAULT and fault == Fault.STALL:
            await asyncio.sleep(HANG_S)
        if sent == TOKENS_BEFORE_FAULT and fault == Fault.CUT_STREAM:
            raise RuntimeError("injected fault: cut stream")
        yield sse_event({"token": token})
        sent += 1
    yield sse_event({"n_tokens": n_tokens}, event="done")


@app.get("/v1/stream")
async def stream(
    n_tokens: int = 50, fault: Fault | None = DEFAULT_FAULT
) -> StreamingResponse:
    if fault == Fault.ERROR_STATUS:
        raise HTTPException(status_code=503, detail="injected fault: error status")
    return StreamingResponse(events(n_tokens, fault), media_type="text/event-stream")
