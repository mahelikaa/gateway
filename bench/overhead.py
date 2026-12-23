import os
import statistics
import subprocess
import sys
import time

import httpx

PROVIDER = "http://127.0.0.1:8101"
GATEWAY = "http://127.0.0.1:8102"
N = 1000
WARMUP = 50


def start(app: str, port: int, **env: str) -> subprocess.Popen:
    command = [sys.executable, "-m", "uvicorn", app]
    options = ["--port", str(port), "--log-level", "critical"]
    return subprocess.Popen(
        command + options, env=os.environ | env, stderr=subprocess.DEVNULL
    )


def wait_until_up(client: httpx.Client, url: str) -> None:
    for _ in range(100):
        try:
            client.get(url)
            return
        except httpx.ConnectError:
            time.sleep(0.1)
    raise RuntimeError(f"{url} did not start")


def ttft_ms(client: httpx.Client, method: str, url: str, **kwargs) -> float:
    started = time.perf_counter()
    first = None
    with client.stream(method, url, **kwargs) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if first is None and line.startswith("data:"):
                first = time.perf_counter()
    return (first - started) * 1000


def report(name: str, samples: list[float]) -> tuple[float, float]:
    cuts = statistics.quantiles(samples, n=100)
    p50, p99 = cuts[49], cuts[98]
    print(f"{name:<8} p50 {p50:6.2f} ms   p99 {p99:6.2f} ms")
    return p50, p99


def main() -> None:
    servers = [
        start("gateway.provider_app:app", 8101, FIRST_TOKEN_S="0", JITTER="0"),
        start("gateway.main:app", 8102, PROVIDER_URL=PROVIDER),
    ]
    direct, gateway = [], []
    try:
        with httpx.Client() as client:
            wait_until_up(client, f"{PROVIDER}/docs")
            wait_until_up(client, f"{GATEWAY}/health")
            for i in range(WARMUP + N):
                a = ttft_ms(client, "GET", f"{PROVIDER}/v1/stream?n_tokens=1")
                body = {"message": "hi", "n_tokens": 1}
                b = ttft_ms(client, "POST", f"{GATEWAY}/v1/chat", json=body)
                if i >= WARMUP:
                    direct.append(a)
                    gateway.append(b)
    finally:
        for server in servers:
            server.terminate()
            server.wait()

    print(f"time to first token, {N} requests each, one at a time")
    d50, d99 = report("direct", direct)
    g50, g99 = report("gateway", gateway)
    print(f"{'added':<8} p50 {g50 - d50:6.2f} ms   p99 {g99 - d99:6.2f} ms")


if __name__ == "__main__":
    main()
