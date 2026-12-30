#!/usr/bin/env python3
"""Legacy standalone cookie-auth server; not used by the current Render image."""

from __future__ import annotations

import hashlib
import hmac
import os
import threading
import time
from collections import deque
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

USER = os.environ.get("BROWSER_USER", "browser")
PASSWORD = os.environ.get("BROWSER_PASSWORD", "")
COOKIE_NAME = "cloud_chrome_session"
COOKIE_TTL = 7 * 24 * 60 * 60
LOGIN_LIMIT = 8
LOGIN_WINDOW_SECONDS = 300
MAX_TRACKED_CLIENTS = 2048


class LoginRateLimiter:
    """Thread-safe rolling window for failed login attempts."""

    def __init__(
        self,
        limit=LOGIN_LIMIT,
        window=LOGIN_WINDOW_SECONDS,
        max_clients=MAX_TRACKED_CLIENTS,
        clock=time.monotonic,
    ):
        self.limit = max(1, int(limit))
        self.window = max(1, int(window))
        self.max_clients = max(1, int(max_clients))
        self.clock = clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        for address, attempts in list(self._failures.items()):
            while attempts and now - attempts[0] >= self.window:
                attempts.popleft()
            if not attempts:
                self._failures.pop(address, None)

    def retry_after(self, address: str) -> int:
        now = self.clock()
        with self._lock:
            self._prune(now)
            attempts = self._failures.get(address)
            if not attempts or len(attempts) < self.limit:
                return 0
            return max(1, int(self.window - (now - attempts[0])) + 1)

    def record_failure(self, address: str) -> None:
        now = self.clock()
        with self._lock:
            self._prune(now)
            attempts = self._failures.get(address)
            if attempts is None:
                if len(self._failures) >= self.max_clients:
                    oldest = min(
                        self._failures,
                        key=lambda key: self._failures[key][-1],
                    )
                    self._failures.pop(oldest, None)
                attempts = deque()
                self._failures[address] = attempts
            attempts.append(now)

    def clear(self, address: str) -> None:
        with self._lock:
            self._failures.pop(address, None)


LOGIN_LIMITER = LoginRateLimiter()


def session_token() -> str:
    return hmac.new(
        PASSWORD.encode(),
        ("cloud-chrome-session:" + USER).encode(),
        hashlib.sha256,
    ).hexdigest()


class Handler(BaseHTTPRequestHandler):
    server_version = "CloudChromeAuth/2.1"

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)

    def valid_session(self) -> bool:
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except Exception:
            return False
        morsel = jar.get(COOKIE_NAME)
        return bool(
            morsel
            and PASSWORD
            and hmac.compare_digest(morsel.value, session_token())
        )

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/auth", "/session"):
            authenticated = self.valid_session()
            status = 204 if authenticated and path == "/auth" else (
                200 if authenticated else 401
            )
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if path == "/browser":
            self.send_response(302)
            self.send_header(
                "Location", "/viewer" if self.valid_session() else "/"
            )
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        self.send_error(404)

    def do_POST(self):
        if urlsplit(self.path).path != "/login":
            self.send_error(404)
            return

        address = self.client_address[0]
        retry_after = LOGIN_LIMITER.retry_after(address)
        if retry_after:
            self.send_response(429)
            self.send_header("Retry-After", str(retry_after))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            length = 0
        if length < 1 or length > 8192:
            self.send_error(400)
            return

        try:
            form = parse_qs(
                self.rfile.read(length).decode("utf-8", "strict"),
                keep_blank_values=True,
                max_num_fields=16,
            )
        except (UnicodeError, ValueError):
            self.send_error(400)
            return

        username = form.get("username", [""])[0]
        password = form.get("password", [""])[0]
        user_ok = hmac.compare_digest(username.encode(), USER.encode())
        password_ok = hmac.compare_digest(password.encode(), PASSWORD.encode())
        authenticated = bool(PASSWORD) and user_ok and password_ok

        if authenticated:
            LOGIN_LIMITER.clear(address)
        else:
            LOGIN_LIMITER.record_failure(address)

        self.send_response(303)
        self.send_header(
            "Location", "/viewer" if authenticated else "/?error=1"
        )
        self.send_header("Cache-Control", "no-store")
        if authenticated:
            self.send_header(
                "Set-Cookie",
                f"{COOKIE_NAME}={session_token()}; Path=/; "
                f"Max-Age={COOKIE_TTL}; HttpOnly; Secure; SameSite=Lax",
            )
        self.end_headers()


if __name__ == "__main__":
    if not PASSWORD:
        raise SystemExit("BROWSER_PASSWORD is required")
    server = ThreadingHTTPServer(("127.0.0.1", 9000), Handler)
    server.serve_forever()
