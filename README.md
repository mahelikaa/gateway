# gateway

LLM gateway in FastAPI. It sits between an app and an LLM provider, streams tokens through, and turns provider failures into clean errors.

The provider here is a mock: it copies the timing of an LLM stream, but has no model behind it.

## Run

```bash
uv sync
uv run uvicorn gateway.provider_app:app --port 8001
uv run uvicorn gateway.main:app --port 8010
```

Start the two servers in separate terminals, then:

```bash
curl -N -X POST http://127.0.0.1:8010/v1/chat \
  -H 'content-type: application/json' \
  -d '{"message": "hi", "n_tokens": 20}'
```

## What happens when things break

| Failure | What the user gets |
|---|---|
| provider is down | `error` event, `provider_unreachable` |
| provider answers with an error status | `error` event, `provider_error_status` |
| first token never comes | `error` event, `provider_timeout`, after 5 s |
| stream goes silent halfway | the tokens so far, then `provider_timeout` after 5 s |
| stream is cut halfway | the tokens so far, then `provider_cut_stream` |
| user leaves halfway | the gateway closes the provider stream, so it stops generating |

Each failure has a test. To see one live, start the provider with `FAULT` set to `slow_start`, `stall`, `error_status` or `cut_stream`.

## Overhead

Time to first token with and without the gateway:

| | p50 | p99 |
|---|---|---|
| direct | 0.26 ms | 0.35 ms |
| through the gateway | 0.71 ms | 0.83 ms |
| added | 0.45 ms | 0.48 ms |

Measured on an Apple M4 laptop: 1000 requests each way, one at a time, everything on the same machine, with the mock's waiting time set to zero. It shows the cost of the extra hop, not how the gateway behaves under load.

```bash
uv run python bench/overhead.py
```

## Test

```bash
uv run pytest
```
