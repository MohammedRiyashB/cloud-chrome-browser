#!/usr/bin/env python3
"""One-command, Render-free Colab launcher for Cloud Chrome.

Starts the relay and browser agent inside the same Colab runtime.
Cloudflare Tunnel should point to http://127.0.0.1:8765.
"""
from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import sys
import time
from getpass import getpass
from pathlib import Path
from urllib.request import urlopen
import re

ROOT = Path(__file__).resolve().parent
PORT = int(os.getenv("PORT", "8765"))
HEALTH_URL = f"http://127.0.0.1:{PORT}/healthz"


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    print("\n[colab-setup] $ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=str(cwd), check=True)


def stop_old_local_processes() -> None:
    try:
        lines = subprocess.check_output(
            ["ps", "-eo", "pid=,args="], text=True
        ).splitlines()
    except Exception:
        return
    for line in lines:
        fields = line.strip().split(None, 1)
        if len(fields) != 2 or not fields[0].isdigit():
            continue
        pid, command = int(fields[0]), fields[1]
        if pid == os.getpid():
            continue
        if ("kaggle_agent.py" in command
                or "uvicorn relay_server:app" in command):
            try:
                os.kill(pid, 15)
            except ProcessLookupError:
                pass


def wait_for_relay(timeout: int = 60) -> dict:
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            with urlopen(HEALTH_URL, timeout=3) as response:
                import json
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            last_error = exc
            time.sleep(1)
    raise RuntimeError(f"Local Colab relay did not become healthy: {last_error}")


def ensure_cloudflared() -> str:
    binary = shutil.which("cloudflared")
    if binary:
        return binary
    target = ROOT / ".cloudflared"
    if not target.is_file() or target.stat().st_size < 1_000_000:
        url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"
        print("[colab-setup] Downloading official Cloudflare Tunnel client...", flush=True)
        with urlopen(url, timeout=90) as response, open(target, "wb") as output:
            shutil.copyfileobj(response, output)
    target.chmod(0o755)
    return str(target)


def start_cloudflare_tunnel() -> str:
    binary = ensure_cloudflared()
    # Replace only an older quick tunnel targeting this local relay.
    try:
        lines = subprocess.check_output(["ps", "-eo", "pid=,args="], text=True).splitlines()
    except Exception:
        lines = []
    for line in lines:
        fields = line.strip().split(None, 1)
        if len(fields) != 2 or not fields[0].isdigit():
            continue
        pid, command = int(fields[0]), fields[1]
        if pid != os.getpid() and "cloudflared tunnel --url http://127.0.0.1:" + str(PORT) in command:
            try:
                os.kill(pid, 15)
            except ProcessLookupError:
                pass
    time.sleep(1)
    log_path = Path("/tmp/cloud-chrome-cloudflared.log")
    log = open(log_path, "w", buffering=1)
    process = subprocess.Popen(
        [binary, "tunnel", "--url", f"http://127.0.0.1:{PORT}", "--no-autoupdate"],
        cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    pattern = re.compile(r"https://[a-z0-9-]+\\.trycloudflare\\.com", re.I)
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            content = log_path.read_text(errors="replace")
        except Exception:
            content = ""
        match = pattern.search(content)
        if match:
            return match.group(0)
        time.sleep(0.5)
    try:
        tail = "\\n".join(log_path.read_text(errors="replace").splitlines()[-12:])
    except Exception:
        tail = "Cloudflare Tunnel log unavailable."
    print("[colab-setup] WARNING: Cloudflare Tunnel URL was not detected.", flush=True)
    print(tail, flush=True)
    return ""


def main() -> None:
    if not (ROOT / "kaggle_agent.py").is_file():
        raise SystemExit("Run colab_bootstrap.py from the cloud-chrome-browser repository.")
    for required in ("relay_server.py", "login.html", "controller.html"):
        if not (ROOT / required).is_file():
            raise SystemExit(f"Required local relay file is missing: {required}")

    os.environ["RELAY_URL"] = f"ws://127.0.0.1:{PORT}"
    if not os.environ.get("RELAY_SECRET", "").strip():
        os.environ["RELAY_SECRET"] = secrets.token_urlsafe(32)
        print("[colab-setup] Generated a new local relay secret.")
    if not os.environ.get("BROWSER_PASSWORD", "").strip():
        os.environ["BROWSER_PASSWORD"] = getpass("Set TV access password: ").strip()
    if not os.environ["BROWSER_PASSWORD"]:
        raise SystemExit("A non-empty BROWSER_PASSWORD is required.")

    os.environ.setdefault("ENABLE_AUDIO", "1")
    os.environ.setdefault("CAPTURE_MODE", "x11grab")
    os.environ.setdefault("BROWSER_HEADLESS", "0")
    os.environ.setdefault("PYTHONUNBUFFERED", "1")

    required_binaries = ("ffmpeg", "Xvfb", "pulseaudio", "pactl", "xdotool")
    missing = [binary for binary in required_binaries if shutil.which(binary) is None]
    if missing:
        run(["apt-get", "update", "-qq"])
        run([
            "apt-get", "install", "-y", "build-essential", "ffmpeg", "xvfb",
            "pulseaudio", "pulseaudio-utils", "xdotool",
        ])

    run([sys.executable, "-m", "pip", "install", "--no-cache-dir", "-r", "requirements.txt"])
    webrtc_requirements = ROOT / "requirements-webrtc.txt"
    if webrtc_requirements.is_file():
        run([sys.executable, "-m", "pip", "install", "--no-cache-dir",
             "-r", "requirements-webrtc.txt"])
    run([sys.executable, "-m", "playwright", "install", "chromium", "--with-deps"])

    stop_old_local_processes()
    time.sleep(2)

    relay_log = open("/tmp/cloud-chrome-local-relay.log", "a", buffering=1)
    relay = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "relay_server:app",
         "--host", "0.0.0.0", "--port", str(PORT),
         "--ws-ping-interval", "20", "--ws-ping-timeout", "60",
         "--timeout-keep-alive", "75"],
        cwd=str(ROOT), env=os.environ.copy(),
        stdout=relay_log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    health = wait_for_relay()
    print("[colab-setup] LOCAL RELAY READY:", health, flush=True)
    print("[colab-setup] Render is not used. Relay and agent run in Colab.", flush=True)
    print("[colab-setup] Cloudflare Tunnel target: http://127.0.0.1:" + str(PORT), flush=True)
    public_url = start_cloudflare_tunnel()
    if public_url:
        print("[colab-setup] PUBLIC TV URL: " + public_url, flush=True)
        print("[colab-setup] PHONE CONTROLLER: " + public_url + "/controller", flush=True)

    print("[colab-setup] Starting local Colab browser agent...", flush=True)
    os.chdir(ROOT)
    os.execvpe(sys.executable, [sys.executable, "-u", "kaggle_agent.py"], os.environ.copy())


if __name__ == "__main__":
    main()
