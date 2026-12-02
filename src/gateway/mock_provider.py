import asyncio
import random
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from itertools import cycle, islice

REPLY = (
    "Haan, main sun rahi hoon. Aaj ka din kaisa gaya? "
    "Mujhe batao kya chal raha hai, main yahin hoon."
)

Sleep = Callable[[float], Awaitable[None]]


@dataclass(frozen=True)
class Speed:
    first_token_s: float = 0.4
    tokens_per_s: float = 60.0
    jitter: float = 0.2


def jittered(base: float, jitter: float, rng: random.Random) -> float:
    return base * rng.uniform(1 - jitter, 1 + jitter)


def reply_tokens(n_tokens: int) -> list[str]:
    words = REPLY.split(" ")
    pieces = [words[0]] + [" " + w for w in words[1:]]
    return list(islice(cycle(pieces), n_tokens))


async def stream_reply(
    n_tokens: int,
    speed: Speed = Speed(),
    rng: random.Random | None = None,
    sleep: Sleep = asyncio.sleep,
) -> AsyncIterator[str]:
    rng = rng or random.Random()
    await sleep(jittered(speed.first_token_s, speed.jitter, rng))
    for i, token in enumerate(reply_tokens(n_tokens)):
        if i > 0:
            await sleep(jittered(1 / speed.tokens_per_s, speed.jitter, rng))
        yield token
