# Cloud Chrome

Cloud Chrome runs Chromium in Google Colab or Kaggle and displays it on a Smart TV through a Render WebSocket relay. GeForce NOW is the default startup page.

## Streaming pipeline

- Chromium runs under Xvfb in the notebook runtime.
- Default H.264 path captures only the GeForce NOW page through Playwright/CDP, then feeds those frames to the T4 NVENC encoder. Chromium tabs, address bars and other desktop UI are excluded from the TV stream.
- Full X11 desktop capture is optional for diagnostics only: set `CAPTURE_MODE=display`.
- When the TV supports H.264 Media Source Extensions and the notebook T4 encoder passes a live probe, the agent uses NVIDIA H.264 NVENC and fragmented MP4.
- AAC audio is included when PulseAudio capture is available and the TV supports the combined MP4 codec.
- Unsupported TV/browser or unavailable NVENC automatically uses the compatibility JPEG stream.
- The relay drops old independent JPEG frames but never drops arbitrary H.264 MP4 chunks.

## Recommended profile

Start with 720p60 for the T4 notebook with 2 CPU threads. Higher resolutions use more capture, encoding and network capacity. 120 FPS and 4K are experimental capture targets, not guaranteed frame rates.

## Render configuration

Configure BROWSER_PASSWORD and RELAY_SECRET on the Render service. Render supplies PORT automatically. Deploy this repository through its Dockerfile. The Render image installs only the lightweight dependencies in `requirements-relay.txt`; browser/encoder packages are not installed into the relay container.

## Notebook setup

Use a fresh Colab notebook, select a T4 GPU runtime when available, download the current repository source, install the full `requirements.txt`, Xvfb/Chromium and FFmpeg, then start `kaggle_agent.py`. Set RENDER_URL and RELAY_SECRET to the Render URL and matching shared secret. Keep the notebook cell running.

The agent checks /dev/nvidia0, FFmpeg h264_nvenc and a real short encode before selecting NVENC. It uses page-only CDP capture by default so no Chromium UI enters the TV stream. Set `CAPTURE_MODE=display` only when you explicitly need the complete Xvfb desktop for diagnostics. Chromium GPU display rendering requires `/dev/dri/renderD128` and remains disabled on this runtime.

## TV and phone controls

Sign in on the TV, enter the six-digit TV pairing PIN on /controller on the phone, and use the analog sticks, ABXY/shoulder buttons and swipeable D-pad. Keyboard, mouse, touch, wheel, fullscreen and sound controls remain available.

## GeForce NOW limitation

GeForce NOW renders games on NVIDIA cloud infrastructure; the notebook T4 does not run the game itself. The T4 re-encodes the captured browser display. NVENC can reduce re-encode CPU/bandwidth cost, but cannot remove network round-trip latency or fix an unsupported Linux browser/DRM/WebRTC client path.

## Resource behavior

- RAM: Chromium and bounded capture/audio buffers.
- T4 VRAM/NVENC: H.264 encoding only; no unverified Chromium hardware-rendering flags.
- Disk: capped Chromium cache under /content/.cloud-chrome-cache (or /tmp fallback).
- CPU: browser work, JPEG capture/decode and audio processing. 720p60 is the recommended starting point.