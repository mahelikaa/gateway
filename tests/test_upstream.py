import httpx
import pytest

from gateway.provider_app import app as provider_app
from gateway.upstream import Event, stream_upstream


def fake_provider(status, chunks, sent):
    async def body():
        for chunk in chunks:
            sent.append(chunk)
            yield chunk

    def handler(request):
        return httpx.Response(status, content=body())

    return httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://provider"
    )


async def test_reads_events_from_the_mock_provider():
    transport = httpx.ASGITransport(app=provider_app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://provider"
    ) as client:
        events = [e async for e in stream_upstream(client, n_tokens=2)]

    assert events == [
        Event("message", {"token": "Haan,"}),
        Event("message", {"token": " main"}),
        Event("done", {"n_tokens": 2}),
    ]


async def test_event_split_across_chunks_is_joined():
    chunks = [b'data: {"tok', b'en": "Haan,"}\n', b"\n"]
    async with fake_provider(200, chunks, sent=[]) as client:
        events = [e async for e in stream_upstream(client, n_tokens=1)]

    assert events == [Event("message", {"token": "Haan,"})]


async def test_first_event_arrives_before_the_second_is_sent():
    chunks = [b'data: {"token": "Haan,"}\n\n', b'data: {"token": " main"}\n\n']
    sent = []
    async with fake_provider(200, chunks, sent) as client:
        stream = stream_upstream(client, n_tokens=2)
        first = await anext(stream)
        sent_by_then = len(sent)
        await stream.aclose()

    assert first == Event("message", {"token": "Haan,"})
    assert sent_by_then == 1


async def test_error_status_raises():
    async with fake_provider(503, [], sent=[]) as client:
        with pytest.raises(httpx.HTTPStatusError):
            [e async for e in stream_upstream(client, n_tokens=1)]
