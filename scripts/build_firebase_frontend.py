#!/usr/bin/env python3
"""Build Firebase Hosting pages from the canonical Cloud Chrome client pages.

The Colab relay and its routes are intentionally not changed by this builder.
Only the Firebase copies receive the cross-origin WebSocket endpoint adapter.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "firebase" / "public"
INJECT = (
    '\n<script src="/backend-config.js"></script>\n'
    '<script src="/backend.js"></script>\n'
)

def replace_once(source: str, pattern: str, replacement: str, label: str, *, regex: bool = False) -> str:
    if regex:
        updated, count = re.subn(pattern, replacement, source, count=1, flags=re.MULTILINE)
    else:
        count = source.count(pattern)
        updated = source.replace(pattern, replacement, 1)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one source match, found {count}")
    return updated

def inject_network_adapter(html: str, label: str) -> str:
    if INJECT.strip() in html:
        return html
    return replace_once(html, "</head>", INJECT + "</head>", f"{label} head")

def build_index() -> str:
    html = (ROOT / "login.html").read_text(encoding="utf-8")
    old = (
        '    const proto = location.protocol === "https:" ? "wss:" : "ws:";\n'
        '    const socket = new WebSocket(proto + "//" + location.host + "/ws");'
    )
    new = (
        '    const backendSocketUrl = window.CloudChromeNetwork.websocket("/ws");\n'
        '    if (!backendSocketUrl) {\n'
        '      $("connect").disabled = false;\n'
        '      $("connect").textContent = "CONNECT";\n'
        '      $("error").textContent = window.CloudChromeNetwork.configurationError();\n'
        '      status("BACKEND URL REQUIRED");\n'
        '      return;\n'
        '    }\n'
        '    const socket = new WebSocket(backendSocketUrl);'
    )
    html = replace_once(html, old, new, "TV viewer WebSocket")
    return inject_network_adapter(html, "TV viewer")

def build_controller() -> str:
    html = (ROOT / "controller.html").read_text(encoding="utf-8")
    old = (
        '    const proto=location.protocol==="https:"?"wss:":"ws:";\n'
        '    const socket=new WebSocket(proto+"//"+location.host+"/controller/ws");'
    )
    new = (
        '    const backendSocketUrl = window.CloudChromeNetwork.websocket("/controller/ws");\n'
        '    if (!backendSocketUrl) {\n'
        '      $("pair-connect").disabled = false;\n'
        '      $("pair-connect").textContent = "CONNECT PHONE";\n'
        '      $("pair-error").textContent = window.CloudChromeNetwork.configurationError();\n'
        '      manualDisconnect = true;\n'
        '      return;\n'
        '    }\n'
        '    const socket=new WebSocket(backendSocketUrl);'
    )
    html = replace_once(html, old, new, "Phone controller WebSocket")
    return inject_network_adapter(html, "Phone controller")

def build_gamepad_lab() -> str:
    html = (ROOT / "gamepad-test.html").read_text(encoding="utf-8")
    telemetry_pattern = (
        r'[ \t]+const proto=location\.protocol==="https:"\?"wss:":"ws:";\n'
        r'[ \t]+let socket;\n'
        r'[ \t]+try\{socket=new WebSocket\(proto\+"//"\+location\.host\+"/gamepad-test/ws"\);\}'
        r'catch\(_\)\{telemetryFailed\(\);return;\}'
    )
    telemetry_replacement = (
        ' const telemetryUrl = window.CloudChromeNetwork.websocket("/gamepad-test/ws");\n'
        ' if(!telemetryUrl){$("colabBadge").textContent="BACKEND URL NEEDED";$("colabBadge").className="pill warn";$("logStatus").textContent=window.CloudChromeNetwork.configurationError();return;}\n'
        ' let socket;\n'
        ' try{socket=new WebSocket(telemetryUrl);}catch(_){telemetryFailed();return;}'
    )
    html = replace_once(html, telemetry_pattern, telemetry_replacement, "Gamepad lab telemetry", regex=True)

    relay_pattern = (
        r'[ \t]+const proto=location\.protocol==="https:"\?"wss:":"ws:";\n'
        r'[ \t]+const socket=new WebSocket\(proto\+"//"\+location\.host\+"/controller/ws"\);relay=socket;'
    )
    relay_replacement = (
        ' const relayUrl = window.CloudChromeNetwork.websocket("/controller/ws");\n'
        ' if(!relayUrl){$("linkError").textContent=window.CloudChromeNetwork.configurationError();return;}\n'
        ' const socket=new WebSocket(relayUrl);relay=socket;'
    )
    html = replace_once(html, relay_pattern, relay_replacement, "Gamepad lab controller relay", regex=True)
    return inject_network_adapter(html, "Gamepad lab")

def configure_backend(origin: str) -> None:
    value = origin.strip()
    try:
        parsed = urlsplit(value)
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid backend URL: {exc}") from exc
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "Backend URL must be an HTTPS origin only, e.g. "
            "https://example-name.trycloudflare.com"
        )
    normalized = f"https://{parsed.netloc}"
    config_path = PUBLIC / "backend-config.js"
    config = config_path.read_text(encoding="utf-8")
    updated, count = re.subn(
        r'backendUrl:\\s*"[^"]*"',
        f"backendUrl: {json.dumps(normalized)}",
        config,
        count=1,
    )
    if count != 1:
        raise RuntimeError("backend-config.js must contain exactly one backendUrl string.")
    config_path.write_text(updated, encoding="utf-8")
    print(f"[firebase-build] configured Colab backend origin: {normalized}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if committed Firebase pages are out of date")
    parser.add_argument("--backend-url", help="set the current Colab HTTPS tunnel origin in backend-config.js")
    args = parser.parse_args()
    if args.check and args.backend_url:
        parser.error("--check cannot be combined with --backend-url")
    if args.backend_url:
        configure_backend(args.backend_url)
    outputs = {
        "index.html": build_index(),
        "controller.html": build_controller(),
        "gamepad-test.html": build_gamepad_lab(),
    }
    mismatches = []
    for name, content in outputs.items():
        target = PUBLIC / name
        if args.check:
            if not target.is_file() or target.read_text(encoding="utf-8") != content:
                mismatches.append(str(target.relative_to(ROOT)))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            print(f"[firebase-build] wrote {target.relative_to(ROOT)} ({len(content)} chars)")
    if mismatches:
        print("[firebase-build] generated pages are missing or stale:", file=sys.stderr)
        for item in mismatches:
            print(f"  - {item}", file=sys.stderr)
        print("[firebase-build] run: python scripts/build_firebase_frontend.py", file=sys.stderr)
        return 1
    if args.check:
        print("[firebase-build] Firebase frontend copies match the canonical source pages.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
