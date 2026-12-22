import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class Event:
    name: str
    data: Any


async def read_events(lines: AsyncIterator[str]) -> AsyncIterator[Event]:
    name = "message"
    data = None
    async for line in lines:
        if line.startswith("event:"):
            name = line.removeprefix("event:").strip()
        elif line.startswith("data:"):
            data = line.removeprefix("data:").strip()
        elif line == "" and data is not None:
            yield Event(name, json.loads(data))
            name = "message"
            data = None


async def stream_upstream(
    client: httpx.AsyncClient, n_tokens: int
) -> AsyncIterator[Event]:
    async with client.stream(
        "GET", "/v1/stream", params={"n_tokens": n_tokens}
    ) as response:
        response.raise_for_status()
        async for event in read_events(response.aiter_lines()):
            yield event
