import json
from typing import Any


def sse_event(data: Any, event: str | None = None) -> str:
    lines = []
    if event is not None:
        lines.append(f"event: {event}")
    lines.append(f"data: {json.dumps(data)}")
    return "\n".join(lines) + "\n\n"
