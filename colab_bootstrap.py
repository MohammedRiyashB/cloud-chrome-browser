#!/usr/bin/env python3
"""One-command Colab/Kaggle setup and launcher for Cloud Chrome.

The notebook cell should pull the latest main branch, set RENDER_URL and
RELAY_SECRET, then run this script. It installs the notebook-side runtime,
including PulseAudio and the required aiortc direct WebRTC P2P input transport.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    print("\n[colab-setup] $ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=str(cwd), check=True)


def main() -> None:
    if not (ROOT / "kaggle_agent.py").is_file():
        raise SystemExit("Run colab_bootstrap.py from the cloud-chrome-browser repository.")

    os.environ.setdefault("RENDER_URL", "https://cloud-chrome-browser.onrender.com")
    if not os.environ.get("RELAY_SECRET", "").strip():
        from getpass import getpass
        os.environ["RELAY_SECRET"] = getpass("Render RELAY_SECRET: ").strip()
    if not os.environ["RELAY_SECRET"]:
        raise SystemExit("RELAY_SECRET is required; copy the exact value configured on Render.")

    os.environ.setdefault("ENABLE_AUDIO", "1")
    os.environ.setdefault("CAPTURE_MODE", "x11grab")
    os.environ.setdefault("BROWSER_HEADLESS", "0")
    os.environ.setdefault("PYTHONUNBUFFERED", "1")

    required_binaries = ("ffmpeg", "Xvfb", "pulseaudio", "pactl", "xdotool")
    missing = [binary for binary in required_binaries if shutil.which(binary) is None]
    if missing:
        run(["apt-get", "update", "-qq"])
        run([
            "apt-get", "install", "-y",
            "build-essential", "ffmpeg", "xvfb",
            "pulseaudio", "pulseaudio-utils", "xdotool",
        ])

    run([sys.executable, "-m", "pip", "install", "--no-cache-dir", "-r", "requirements.txt"])
    webrtc_requirements = ROOT / "requirements-webrtc.txt"
    if not webrtc_requirements.is_file():
        raise SystemExit("Direct WebRTC P2P is mandatory; requirements-webrtc.txt is missing.")
    run([
        sys.executable, "-m", "pip", "install", "--no-cache-dir",
        "-r", "requirements-webrtc.txt",
    ])

    run([
        sys.executable, "-m", "playwright", "install", "chromium", "--with-deps",
    ])

    print(
        "\n[colab-setup] Dependencies ready. Starting the Colab agent. "
        "It will authenticate to Render, require direct WebRTC P2P input, prestart Chromium/Xvfb, initialize "
        "PulseAudio, verify NVIDIA NVENC, and keep reconnecting automatically.",
        flush=True,
    )
    os.chdir(ROOT)
    os.execvpe(
        sys.executable,
        [sys.executable, "-u", "kaggle_agent.py"],
        os.environ.copy(),
    )


if __name__ == "__main__":
    main()
