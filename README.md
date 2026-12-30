# Cloud Chrome

Cloud Chrome runs Chromium in a Kaggle notebook and presents a normal web-browsing session to a TV or browser through a lightweight Render WebSocket relay. It opens Google as the default start page; users can navigate to any supported website.

## Current architecture

- **Kaggle** runs Chromium and captures JPEG screenshots.
- **Render** authenticates the Kaggle agent and the TV viewer, then relays JPEG frames and input commands.
- **TV** displays the remote Chromium screen and accepts USB mouse, touchscreen, and keyboard / TV-remote input.
- **Phone controller** opens `/controller`, enters the six-digit PIN shown on the TV, and sends a standard virtual Gamepad API state to Chromium.
- No VNC/noVNC server is used.

The current screen transport is WebSocket JPEG frame streaming, not WebRTC. Audio is disabled in the current Kaggle relay agent.

## Phone gamepad

1. Open the TV site and sign in with `BROWSER_PASSWORD`.
2. The TV shows a six-digit phone-controller PIN.
3. Open `https://YOUR-RENDER-HOST/controller` on the phone and enter the PIN.
4. Rotate the phone to landscape. The virtual pad maps to the standard Gamepad API indices: A/B/X/Y, LB/RB, LT/RT, Back/Start, L3/R3, D-pad, both sticks, and Guide.
5. The PIN is valid for the active TV session. Disconnecting the TV session invalidates it.

The gamepad is software-emulated in the Chromium page. Game sites that require a physical USB/Bluetooth controller, trusted native Gamepad events, or a specific browser / operating-system feature may not accept it.

## Stream profiles

Choose a profile on the TV login page:

| Profile | Capture size | Target frame rate | Notes |
|---|---:|---:|---|
| 720p | 1280 × 720 | 16 FPS | Lower bandwidth |
| 1080p | 1920 × 1080 | 12 FPS | Recommended starting point |
| 1440p | 2560 × 1440 | 9 FPS | Experimental |
| 4K | 3840 × 2160 | 5 FPS | Experimental, high CPU / memory / bandwidth use |

These are capture targets, not guaranteed delivered frame rates. The Kaggle CPU, notebook limits, Chromium software rendering, Render relay, home uplink/downlink, TV browser decoding, and GeForce NOW browser compatibility all affect the actual result. A 0–1 ms cloud round-trip is not physically achievable over this internet path; check the phone page's relay RTT as a basic network measurement, not as total game-input latency.

## Render configuration

Keep these environment variables configured in the Render service:

- `BROWSER_PASSWORD`: password used by the TV viewer.
- `RELAY_SECRET`: shared secret used by the Kaggle agent.

Render supplies `PORT` automatically. Deploy the Docker service from the repository's `Dockerfile`.

## Kaggle agent

Install the repository requirements, install Playwright Chromium and its system dependencies, then start `kaggle_agent.py` with:

- `RENDER_URL=https://YOUR-RENDER-HOST`
- `RELAY_SECRET` equal to the Render value.

Keep the notebook cell running while using the TV. If the agent is restarted, pull the latest `main` branch first.

## Browser compatibility and limitations

This is a remote Chromium browser prototype. Some websites may require DRM/CDM, hardware decoding, GPU features, or browser APIs unavailable in Kaggle. A Windows user-agent string cannot add those capabilities.

Kaggle sessions are temporary. Render Free services can sleep and have limited resources. Higher resolutions can reduce frame rate or cause memory / CPU pressure. Start with 1080p or 720p and move up only when the measured stream remains stable.
