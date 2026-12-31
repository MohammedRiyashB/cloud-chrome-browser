"""In-memory sessions with separate host/TV credentials and a short phone pairing PIN."""
from __future__ import annotations

import hashlib
import secrets
import time
from dataclasses import dataclass, field
from typing import Any


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class SessionState:
    session_id: str
    expires_at: int
    token_hashes: dict[str, str]
    phone_pin_hash: str
    phone_pin_expires_at: int = field(default_factory=lambda: int(time.time()) + 21600)
    host: Any = None
    clients: dict[str, Any] = field(default_factory=dict)
    client_roles: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    last_seen: int = field(default_factory=lambda: int(time.time()))


class SessionRegistry:
    MAX_SESSIONS = 100

    def __init__(self):
        self.sessions: dict[str, SessionState] = {}

    def create(self, ttl_seconds: int = 43200):
        now = int(time.time())
        for sid, state in list(self.sessions.items()):
            if state.expires_at <= now:
                self.remove(sid)
        if len(self.sessions) >= self.MAX_SESSIONS:
            raise RuntimeError("active session limit reached")

        sid = secrets.token_urlsafe(18)
        # Host and TV keep high-entropy credentials. Phone pairs with a unique
        # six-digit PIN and exchanges it for a high-entropy token.
        tokens = {role: secrets.token_urlsafe(32) for role in ("host", "tv")}
        pin = self._new_phone_pin()
        state = SessionState(
            sid,
            now + max(300, min(ttl_seconds, 86400)),
            {role: token_hash(value) for role, value in tokens.items()},
            token_hash(pin),
        )
        self.sessions[sid] = state
        return state, tokens, pin

    def get(self, sid: str):
        state = self.sessions.get(sid)
        if state and state.expires_at <= int(time.time()):
            self.remove(sid)
            return None
        return state

    def authenticate_phone_pin(self, state: SessionState, pin: str) -> bool:
        return bool(
            isinstance(pin, str)
            and len(pin) == 6
            and pin.isascii()
            and pin.isdigit()
            and state.phone_pin_expires_at > int(time.time())
            and secrets.compare_digest(state.phone_pin_hash, token_hash(pin))
        )

    def issue_phone_token(self, state: SessionState) -> str:
        token = secrets.token_urlsafe(32)
        state.token_hashes["phone"] = token_hash(token)
        return token

    def _new_phone_pin(self, excluding_session_id: str | None = None) -> str:
        """Generate a PIN that is unique across every active session."""
        used_hashes = set()
        for session_id in list(self.sessions):
            state = self.get(session_id)
            if state and session_id != excluding_session_id:
                used_hashes.add(state.phone_pin_hash)
        for _ in range(256):
            pin = f"{secrets.randbelow(1_000_000):06d}"
            if token_hash(pin) not in used_hashes:
                return pin
        raise RuntimeError("could not allocate a unique phone pairing PIN")

    def find_by_token(self, role: str, token: str) -> SessionState | None:
        """Find an active session by a high-entropy role token."""
        if role not in {"host", "tv", "phone"} or not isinstance(token, str) or not token:
            return None
        for session_id in list(self.sessions):
            state = self.get(session_id)
            if state and self.authenticate(state, role, token):
                return state
        return None

    def find_by_phone_pin(self, pin: str) -> SessionState | None:
        """Find the active session matching a six-digit pairing PIN."""
        if not isinstance(pin, str) or len(pin) != 6 or not pin.isascii() or not pin.isdigit():
            return None
        for session_id in list(self.sessions):
            state = self.get(session_id)
            if state and self.authenticate_phone_pin(state, pin):
                return state
        return None

    def rotate_phone_pin(self, state: SessionState) -> str:
        """Replace the current pairing PIN and return the new value once."""
        old_hash = state.phone_pin_hash
        for _ in range(256):
            pin = self._new_phone_pin(excluding_session_id=state.session_id)
            if token_hash(pin) != old_hash:
                break
        else:
            raise RuntimeError("could not rotate phone pairing PIN")
        state.phone_pin_hash = token_hash(pin)
        state.phone_pin_expires_at = int(time.time()) + 21600
        # A newly displayed PIN invalidates the previously paired phone token.
        state.token_hashes.pop("phone", None)
        return pin

    def authenticate(self, state: SessionState, role: str, token: str) -> bool:
        stored = state.token_hashes.get(role)
        return bool(stored and isinstance(token, str) and secrets.compare_digest(stored, token_hash(token)))

    def remove(self, sid: str):
        self.sessions.pop(sid, None)

    def update_metrics(self, state: SessionState, metrics):
        state.metrics = metrics
        state.last_seen = int(time.time())
