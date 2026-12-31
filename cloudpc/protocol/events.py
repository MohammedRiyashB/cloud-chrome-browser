"""Strict JSON event validation for phone keyboard and TV mouse controls."""
from __future__ import annotations
import json
MAX_MESSAGE_BYTES = 2048
ALLOWED_TYPES = {"key", "pointer", "button", "wheel"}

def parse_event(raw: str | bytes) -> dict:
    data = raw.encode() if isinstance(raw, str) else raw
    if len(data) > MAX_MESSAGE_BYTES: raise ValueError("event too large")
    try: event = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc: raise ValueError("invalid JSON event") from exc
    if not isinstance(event, dict) or event.get("type") not in ALLOWED_TYPES: raise ValueError("unsupported event")
    kind = event["type"]
    if kind == "key":
        if event.get("action") not in {"down", "up"} or not isinstance(event.get("code"), str) or len(event["code"]) > 32: raise ValueError("invalid key event")
    elif kind == "pointer":
        if any(not isinstance(event.get(k), (int, float)) or not 0 <= event[k] <= 1 for k in ("x", "y")): raise ValueError("invalid pointer coordinates")
    elif kind == "button":
        if event.get("action") not in {"down", "up"} or event.get("button") not in {"left", "middle", "right"}: raise ValueError("invalid pointer button")
    elif kind == "wheel":
        if any(not isinstance(event.get(k), int) or abs(event[k]) > 1200 for k in ("dx", "dy")): raise ValueError("invalid wheel delta")
    return event
