#!/usr/bin/env python3
import hashlib
import hmac
import os
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

USER = os.environ.get("BROWSER_USER", "browser")
PASSWORD = os.environ.get("BROWSER_PASSWORD", "")
COOKIE_NAME = "cloud_chrome_session"
COOKIE_TTL = 7 * 24 * 60 * 60

def session_token():
    # Password is the HMAC key; no plaintext password is ever sent to the browser cookie.
    return hmac.new(
        PASSWORD.encode("utf-8"),
        ("cloud-chrome-session:" + USER).encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

class Handler(BaseHTTPRequestHandler):
    server_version = "CloudChromeAuth/1.0"

    def log_message(self, fmt, *args):
        # Do not log form bodies or credentials.
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)

    def send_text(self, code, body, content_type="text/plain; charset=utf-8", headers=None):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if headers:
            for key, value in headers:
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def valid_session(self):
        raw = self.headers.get("Cookie", "")
        jar = SimpleCookie()
        try:
            jar.load(raw)
        except Exception:
            return False
        morsel = jar.get(COOKIE_NAME)
        if not morsel or not PASSWORD:
            return False
        return hmac.compare_digest(morsel.value, session_token())

    def do_GET(self):
        if self.path.startswith("/auth"):
            self.send_response(204 if self.valid_session() else 401)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if self.path.startswith("/session"):
            self.send_response(200 if self.valid_session() else 401)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if self.path.startswith("/browser"):
            if self.valid_session():
                user_agent = self.headers.get("User-Agent", "").lower()
                legacy_tizen = any(token in user_agent for token in (
                    "tizenbrowser", "smart-tv", "smarttv", "tizen"
                ))
                self.send_response(302)
                if legacy_tizen:
                    location = "/vnc_lite.html?v=tv-compat-20261230&encrypt=1&path=websockify&scale=true&title=Cloud%20Chrome"
                else:
                    location = "/modern/vnc.html?host=cloud-chrome-browser.onrender.com&port=443&encrypt=1&path=websockify&autoconnect=1&resize=scale&quality=5&compression=1&reconnect=1&reconnect_delay=1500&v=gesture-fix-20261230"
                self.send_header("Location", location)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            else:
                self.send_response(302)
                self.send_header("Location", "/")
                self.end_headers()
            return
        self.send_text(404, "Not found")

    def do_POST(self):
        if not self.path.startswith("/login"):
            self.send_text(404, "Not found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length < 1 or length > 8192:
            self.send_text(400, "Invalid login request")
            return
        fields = parse_qs(self.rfile.read(length).decode("utf-8", "replace"), keep_blank_values=True)
        entered_user = fields.get("username", [""])[0]
        entered_password = fields.get("password", [""])[0]
        valid = (
            bool(PASSWORD)
            and hmac.compare_digest(entered_user.encode("utf-8"), USER.encode("utf-8"))
            and hmac.compare_digest(entered_password.encode("utf-8"), PASSWORD.encode("utf-8"))
        )
        if not valid:
            self.send_response(303)
            self.send_header("Location", "/?error=1")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        cookie = "%s=%s; Path=/; Max-Age=%d; HttpOnly; Secure; SameSite=Lax" % (
            COOKIE_NAME, session_token(), COOKIE_TTL
        )
        self.send_response(303)
        self.send_header("Set-Cookie", cookie)
        self.send_header("Location", "/browser")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

if __name__ == "__main__":
    if not PASSWORD:
        raise SystemExit("BROWSER_PASSWORD is required")
    ThreadingHTTPServer(("127.0.0.1", 9000), Handler).serve_forever()
