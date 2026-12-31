#!/usr/bin/env bash
set -euo pipefail
if [[ "$(id -u)" -ne 0 ]]; then echo "Run with sudo: sudo bash scripts/install_host_deps.sh" >&2; exit 1; fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends qemu-system-x86 qemu-system-gui qemu-utils ovmf swtpm swtpm-tools xvfb xdotool x11-xserver-utils ffmpeg pulseaudio pulseaudio-utils libsdl2-2.0-0 libglib2.0-0 libsm6 libxext6 libxrender1 libx11-6 python3-dev python3-venv build-essential pkg-config
cd "$(dirname "$0")/.."
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-cloudpc.txt -r requirements-host.txt
echo "Activate .venv, then run: python -m cloudpc.vm_host.cli doctor"
