import random

import pytest

from gateway.mock_provider import Speed, stream_reply


async def collect(**kwargs):
    delays = []

    async def fake_sleep(seconds):
        delays.append(seconds)

    tokens = [
        t async for t in stream_reply(sleep=fake_sleep, rng=random.Random(0), **kwargs)
    ]
    return tokens, delays


async def test_streams_requested_number_of_tokens():
    tokens, _ = await collect(n_tokens=50)

    assert len(tokens) == 50


async def test_tokens_join_back_into_text():
    tokens, _ = await collect(n_tokens=5)

    assert "".join(tokens) == "Haan, main sun rahi hoon."


async def test_first_token_waits_longer_than_the_rest():
    speed = Speed(first_token_s=0.5, tokens_per_s=50, jitter=0)

    _, delays = await collect(n_tokens=10, speed=speed)

    assert delays == pytest.approx([0.5] + [0.02] * 9)


async def test_jitter_stays_within_bounds():
    speed = Speed(first_token_s=1.0, tokens_per_s=10, jitter=0.2)

    _, delays = await collect(n_tokens=500, speed=speed)

    assert 0.8 <= delays[0] <= 1.2
    assert all(0.08 <= d <= 0.12 for d in delays[1:])
    assert len(set(delays)) > 1
