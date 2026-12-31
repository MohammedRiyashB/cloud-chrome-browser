# Windows 11 Cloud PC

A self-hosted remote Windows 11 VM system. **Render is the small HTTPS/WSS control plane.** An authorized Linux host runs QEMU/KVM. The TV browser receives the Windows desktop over WebRTC and sends mouse input; the phone sends keyboard and clipboard text.

This is not a Chromium browser and not a hosted Windows service. You supply a Windows 11 ISO and a valid Windows license.

## Components

- **Linux VM host:** QEMU/KVM, Secure-Boot OVMF, TPM 2.0 via swtpm, local qcow2 disk, Xvfb desktop capture, WebRTC host agent.
- **Render:** session creation, independent host/TV/phone tokens, WebSocket signaling and telemetry. Video is not relayed through Render.
- **TV:** H.264 WebRTC playback, mouse movement, clicks, scroll and monitoring.
- **Phone:** live typing, special keys, shortcuts and clipboard paste.
- **TURN:** optional coturn-compatible relay for restrictive NATs.

See [ARCHITECTURE.md](ARCHITECTURE.md), [cloudpc/README.md](cloudpc/README.md), and the [Kaggle hosting limitation](KAGGLE.md).

## Requirements

A Linux x86_64 host with writable `/dev/kvm`, QEMU system x86 + qemu-img, Secure-Boot OVMF CODE/VARS files, swtpm, SDL display support, Xvfb, xdotool and enough system RAM. Default VM sizing is 8 GiB RAM, 2 vCPUs and a 96 GiB dynamically allocated qcow2 disk, leaving host CPU capacity for desktop capture and WebRTC. `doctor` fails closed when KVM, firmware or desktop capture prerequisites are missing.

## Render setup

Deploy the repository's Docker service with health check `/healthz`. In Render Environment set:

| Variable | Required | Meaning |
|---|---:|---|
| `CLOUDPC_API_KEY` | Yes | Long random key to create/revoke sessions |
| `CLOUDPC_ALLOWED_ORIGINS` | Yes | Exact client browser origin, e.g. `https://cloud-chrome-browser.onrender.com` |
| `CLOUDPC_TURN_URLS` | Optional | TURN/TURNS URLs from your coturn service |
| `CLOUDPC_TURN_SECRET` | Optional | coturn shared secret for temporary credentials |
| `CLOUDPC_TURN_TTL` | Optional | TURN credential lifetime (seconds) |

Do not put real API keys, session tokens or Windows license keys in Git.

## Linux host installation

```bash
git clone https://github.com/MohammedRiyashB/cloud-chrome-browser.git
cd cloud-chrome-browser
sudo bash scripts/install_host_deps.sh
source .venv/bin/activate
python -m cloudpc.vm_host.cli doctor
```

If `doctor` reports blockers, stop and use a host that actually exposes KVM and the required firmware. An NVIDIA GPU may be detected, but the current aiortc H.264 sender uses its software encoder. The FFmpeg NVENC probe reports hardware capability only; NVENC is not yet wired into the live WebRTC sender.

## Create and start a session

Create a session (the command asks for the Render API key securely):

```bash
python -m cloudpc.session_cli --control-plane https://cloud-chrome-browser.onrender.com
```

It prints a session ID and distinct host, TV and phone tokens. Keep these private. On the host:

```bash
export CLOUDPC_HOST_TOKEN='HOST_TOKEN_FROM_SESSION'
export CLOUDPC_DATA_DIR=/var/lib/cloudpc-work
export CLOUDPC_PERSIST_DIR=/mnt/persistent/cloudpc
export CLOUDPC_MEMORY_MB=8192
export CLOUDPC_CPUS=4
export CLOUDPC_WIDTH=1920
export CLOUDPC_HEIGHT=1080
export CLOUDPC_FPS=60
export CLOUDPC_BITRATE_KBPS=16000

# First boot: install from your Windows 11 ISO
python -m cloudpc.host_runtime --iso /path/to/Windows11.iso \
  --control-plane https://cloud-chrome-browser.onrender.com --session-id SESSION_ID

# After Windows is installed: omit --iso to boot the existing qcow2 disk
python -m cloudpc.host_runtime \
  --control-plane https://cloud-chrome-browser.onrender.com --session-id SESSION_ID
```

Open `/tv` on the television and enter the TV access password. The TV displays a fresh six-digit phone pairing PIN. Open `/controller` on the phone and enter only that PIN; the phone does not need the session ID or a role token. The PIN is exchanged for a scoped phone token and expires after six hours.

## Storage semantics

Live qcow2 writes stay on fast local storage. After the guest confirms a clean Windows shutdown, disk, UEFI NVRAM and TPM state are copied into an immutable snapshot generation. A `CURRENT` pointer selects the completed generation. The host waits up to `CLOUDPC_CHECKPOINT_TIMEOUT` seconds (default 3600) for the copy. If Windows shutdown is not confirmed or QEMU has to be force-killed, the checkpoint is skipped. Sudden host/runtime deletion can lose changes since the last successful checkpoint.

## Performance, audio and GPU boundary

The default profile is 1920×1080 at 60 FPS and 12 Mbps. This is a target to benchmark, not a guarantee. The TV displays decoded FPS, bitrate, RTT, packet loss and audio jitter; the host reports capture FPS, capture time, CPU/RAM and each detected GPU.

The Windows guest uses generic VGA: PCI/vGPU passthrough is not configured, so Windows 3D/game rendering is not guaranteed accelerated. The host can probe whether FFmpeg NVENC is available, but the live aiortc H.264 sender currently uses software encoding. NVENC is **not** yet wired into the live sender. QEMU HDA routes Windows audio to a PulseAudio null sink; the host captures its monitor as 48 kHz stereo WebRTC audio (Opus). If loopback capture is unavailable, the audio track sends silence and telemetry marks it inactive.

TV input is mouse-only: movement, left/middle/right clicks and wheel. Phone input is keyboard-only: the K120 layout's letters, digits, punctuation, modifiers, function keys, navigation cluster and numeric keypad. The host enforces this role allowlist for every data-channel event. Every visible phone key has a QEMU qcode mapping; unknown codes are rejected rather than ignored. Pressed phone keys and TV mouse buttons are tracked per peer and released on disconnect. Mouse movement uses an unordered no-retransmit data channel; the host coalesces stale positions. Keyboard and click events use a reliable channel. 0 ms end-to-end latency is impossible; the goal is low and stable measured latency. Audio/video quality and frame rate must be benchmarked on the actual VM and network.

## Hosted notebook restrictions

Kaggle is not a supported host for this Windows remote-desktop workload: Kaggle's Acceptable Use Policy restricts compute to ML/data-science activity and prohibits server-farming/resource abuse. Do not run the Cloud PC host on Kaggle. Use an authorized Linux KVM VM with persistent storage instead. The host runtime fails closed when it detects Kaggle.



## Security and known limitations

- Session creation/revocation requires the Render API key. Host, TV and phone each get independent high-entropy tokens; only hashes are stored.
- WSS signaling requires role authentication, expiry, bounded messages/rates and browser-origin allowlisting.
- WebRTC media/data channels are protected by DTLS-SRTP/DTLS. QMP stays on a local Unix socket; no public VNC/QMP service is exposed.
- Clipboard text is size-limited and typed only into the VM display.
- Session registry currently uses single-process memory. A Render restart clears active sessions. Do not horizontally scale until shared Redis/Valkey session storage exists.
- TURN is optional and not bundled.
- CI validates code contracts, not actual KVM access, Windows guest installation or 1080p60 performance. Hardware integration remains to be tested on the chosen host.

## Tests

```bash
python -m compileall -q cloudpc
python -m unittest discover -s cloudpc/tests -v
python scripts/check_frontend_js.py
```
