# Cloud Chrome — Remote Chromium + WebRTC

Cloud Chrome runs a real Linux Chromium browser on the server. The TV, phone, or tablet opens a Chrome-style remote-control interface and receives the remote browser screen over WebRTC.

## Features
- Real non-headless Chromium process running on an Xvfb virtual display, separate from the TV's built-in browser engine. Xvfb is not a VNC server.
- Chrome-style tabs, address/search bar, back, forward, reload, zoom and fullscreen.
- WebSocket signaling and WebRTC video transport.
- Optional PulseAudio loopback sent as a WebRTC audio track.
- Pointer/touch, mouse wheel, keyboard and virtual gamepad forwarding.
- Password-protected single-client browser session.
- No VNC/noVNC server and no FFmpeg command-line process. PyAV (the Python FFmpeg binding) performs WebRTC frame encoding.

## Render environment
BROWSER_PASSWORD is already configured in the current Render service; keep it secret.
Render supplies PORT automatically.

Optional tuning:
- BROWSER_WIDTH=1280
- BROWSER_HEIGHT=720
- STREAM_FPS=12 (allowed range 5–20)
- STREAM_JPEG_QUALITY=58 (allowed range 35–85)
- TURN_URL: TURN URL(s), comma-separated, e.g. turn:turn.example:3478
- TURN_USERNAME: TURN username
- TURN_CREDENTIAL: TURN password/credential

## WebRTC networking
The app uses a STUN server by default. For a Render deployment, configure a TURN relay service and set TURN_URL, TURN_USERNAME and TURN_CREDENTIAL. A TURN relay is normally required when the hosting platform does not expose an inbound UDP media port. The browser UI will show whether TURN variables are configured.

## GeForce NOW compatibility
This is a Linux Chromium remote-browser prototype, not an NVIDIA-certified GeForce NOW client. GeForce NOW may reject Linux Chromium or require DRM/CDM, accelerated video decoding, GPU features or APIs unavailable in this container. Changing the user agent cannot add those capabilities.

## Performance limits
Render Free has limited CPU and memory, sleeps when inactive, and has no dedicated GPU. The screenshot-to-WebRTC pipeline is CPU intensive and is only a functional prototype on that plan; smooth low-latency gaming is not promised. A larger VM with more CPU/RAM and GPU acceleration is needed for a serious gaming browser. The optional audio track depends on PulseAudio successfully starting in the container.

The browser is private to whoever knows BROWSER_PASSWORD. Do not share it.
