"""Strict JSON validation for TV and phone input events."""
from __future__ import annotations
import json
MAX_MESSAGE_BYTES=8192
ALLOWED_TYPES={"key","pointer","button","wheel","text","ping"}
def parse_event(raw:str|bytes)->dict:
    data=raw.encode("utf-8") if isinstance(raw,str) else raw
    if len(data)>MAX_MESSAGE_BYTES: raise ValueError("event too large")
    try: event=json.loads(data)
    except (UnicodeDecodeError,json.JSONDecodeError) as exc: raise ValueError("invalid JSON") from exc
    if not isinstance(event,dict) or event.get("type") not in ALLOWED_TYPES: raise ValueError("unsupported event")
    kind=event["type"]
    if kind=="key":
        if event.get("action") not in {"down","up"} or not isinstance(event.get("code"),str) or len(event["code"])>32: raise ValueError("invalid key")
    elif kind=="pointer":
        if any(type(event.get(k)) not in (int,float) or not 0<=event[k]<=1 for k in ("x","y")): raise ValueError("invalid pointer")
    elif kind=="button":
        if event.get("action") not in {"down","up"} or event.get("button") not in {"left","middle","right"}: raise ValueError("invalid button")
    elif kind=="wheel":
        if any(type(event.get(k)) is not int or abs(event[k])>1200 for k in ("dx","dy")): raise ValueError("invalid wheel")
    elif kind=="text":
        if not isinstance(event.get("text"),str) or len(event["text"])>4096: raise ValueError("invalid text")
    return event
