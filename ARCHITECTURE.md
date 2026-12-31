# Cloud Chrome Architecture

## 1. Scope

Cloud Chrome runs Chromium in a notebook runtime and relays the resulting browser session to a TV-facing web client. A paired phone sends virtual-gamepad data directly to Colab with WebRTC; Render provides authentication and SDP signalling only.

The system has four independently running parts:

1. **Notebook browser agent** — Playwright, Chromium, virtual display, capture, optional encoding, and input injection.
2. **Render relay** — FastAPI/WebSocket service that authenticates the agent, serves the browser clients, pairs the phone, and forwards frames and input.
3. **TV viewer** — browser-based full-screen viewer and remote-input surface.
4. **Phone controller** — browser-based touch controls that publish controller state after PIN pairing.

The Render Docker image is the relay application only. It does not contain the notebook Chromium agent, CUDA, a T4 GPU, or the NVENC runtime.

## 2. Logical topology

```mermaid
flowchart LR
  subgraph CLIENTS["Client devices"]
    TV["TV browser<br/>viewer"]
    PHONE["Phone browser<br/>controller"]
  end
  subgraph CLOUD["Render service"]
    RELAY["FastAPI relay<br/>auth · pairing · WebSockets"]
  end
  subgraph NOTEBOOK["Colab / Kaggle runtime"]
    AGENT["kaggle_agent.py"]
    CHROME["Playwright Chromium<br/>persistent app window"]
    CAPTURE["Xvfb display<br/>FFmpeg x11grab"]
    ENCODE["FFmpeg<br/>NVIDIA NVENC H.264 only"]
    INPUT["Chromium Gamepad API shim<br/>touch-only virtual pad"]
  end
  TV <-->|HTTPS / WSS| RELAY
  PHONE <-->|PIN + SDP signalling / WSS| RELAY
  PHONE <-->|Direct WebRTC DataChannels| AGENT
  RELAY <-->|authenticated WSS| AGENT
  AGENT --> CHROME
  CHROME --> CAPTURE --> ENCODE --> AGENT --> RELAY
  RELAY --> TV
  AGENT --> INPUT --> CHROME
```

This is a logical view; it is not a deployment diagram for a horizontally scaled service.

## 3. Repository components

| Path | Responsibility |
|---|---|
| `relay_server.py` | FastAPI relay process used by the Docker image. |
| `Dockerfile` | Builds the lightweight Python 3.15.3 slim Bookworm relay container. |
| `requirements-relay.txt` | Relay runtime dependencies. |
| `kaggle_agent.py` | Notebook-side Playwright/Chromium agent and relay connection. |
| `nvenc_stream.py` | Optional hardware-encoder path and stream helpers. |
| `requirements.txt` | Notebook/agent Python dependencies. |
| `login.html` | Current TV login, playback, and browser-input client served by the relay. |
| `controller.html` | Current phone pairing and touch-controller client. |
| `server.py` | Notebook-side Playwright Chromium lifecycle, browser input, capture, and touch-only Gamepad API injection. |
| `tests/` | Contract, relay integration, release-manifest, legacy-hardening, and frontend syntax tests. |
| `scripts/release_target.py` | Strict parser for the exact source SHA recorded in release trigger manifests. |
| `tests/` | Contract, relay integration, and frontend syntax checks. |

The production Dockerfile uses `python:3.15.3-slim-bookworm`, installs `requirements-relay.txt`, copies `relay_server.py`, `login.html`, and `controller.html`, exposes port `10000`, and starts one Uvicorn worker. The notebook agent is launched separately.

### Legacy standalone files

The following files are retained as historical/standalone components. They are **not** part of the current Render Docker image and are not connected to its routes:

| Path | Legacy behavior | Current status |
|---|---|---|
| `auth_server.py` | Separate cookie-authentication HTTP server on `127.0.0.1:9000`. | Standalone legacy service; hardened but not used by Render. |
| `control_server.py` | Separate FFmpeg/WebSocket/Xdotool stream and input service on `127.0.0.1:9001`. | Standalone legacy service; hardened but not used by Render. |
| `viewer.html` | Older viewer connects to `/stream`. | Incompatible with the current relay, which exposes TV streaming on `/ws`; not served by the production Dockerfile. |
| `start.sh` and `nginx.conf.template` | Older Nginx startup path; the script expects `/etc/nginx/templates/default.conf.template`. | Not used by the current Dockerfile, which starts Uvicorn directly. |

Do not combine the legacy files with the current relay or advertise them as supported deployment paths without adding route, packaging, and integration tests. Their presence in the source tree does not mean they are deployed.

## 4. Network interfaces

| Interface | Purpose | Trust requirement |
|---|---|---|
| `/` | TV entry/login interface | TV access authentication |
| `/ws` | TV video and browser-input WebSocket | Authenticated TV session |
| `/controller` | Phone controller page | Pairing required before control |
| `/controller/ws` | PIN pairing, keepalive and SDP signalling only; no controller payloads | Short-lived six-digit pairing PIN |
| `/agent` | Notebook agent WebSocket | Shared `RELAY_SECRET` |
| `/healthz` | Service/agent health status | Treat as operational metadata, not a control interface |

All public deployment traffic should use HTTPS/WSS. Do not expose an unauthenticated relay or reuse the same secret for TV access and agent authentication.

## 5. Main data paths

### 5.1 Browser startup and agent connection

1. The notebook starts the agent and its configured virtual display.
2. The agent starts Playwright Chromium and creates the persistent browser context/window.
3. The agent authenticates to the relay using `RELAY_SECRET`.
4. The relay records agent connectivity for the active browser session.
5. The TV client authenticates and connects to the TV WebSocket.

### 5.2 Video delivery

1. The agent starts Xvfb and launches the persistent Chromium app window inside it.
2. FFmpeg captures the Xvfb display directly with `x11grab`; CDP image capture is not part of the stream pipeline.
3. FFmpeg encodes the captured frames with `h264_nvenc` into fragmented MP4/H.264.
4. The relay forwards only H.264/MSE data to the TV; non-MSE stream configuration is rejected.
5. If Xvfb, `x11grab`, NVENC, or TV MSE is unavailable, the stream stops with an error rather than changing transport.
6. Auto changes the H.264 profile between 720p60 and 720p30 based on playback buffering and relay backpressure, not raw internet bandwidth.

The capture FPS and resolution are targets, not guaranteed delivered or displayed rates.

### 5.3 Input and controller delivery

The configured controller source is the phone's touchscreen virtual gamepad. A physical/Bluetooth controller is not required, and this build does not use Linux `uinput` or `python-evdev`.

After six-digit PIN authentication through `/controller/ws`, the phone and Colab agent negotiate a direct WebRTC peer connection. Render forwards only the authenticated SDP offer/answer and connection status. The controller payloads never pass through Render.

Two binary DataChannels are used:

- `cc-analog-v2`: unordered with zero retransmits. Fixed 19-byte packets carry a uint32 sequence number, monotonic timestamp, four signed 16-bit stick axes, and two 8-bit analog triggers. The phone samples at a best-effort 120 Hz; the Colab receiver rejects stale/out-of-order sequence values and retains only the latest state.
- `cc-buttons-v2`: ordered and reliable. Fixed 7-byte packets carry sequence, button index and value for digital buttons. The phone sends a current-state snapshot when the channels open/recover.

The analog DataChannel returns a compact binary acknowledgement periodically. The phone displays the measured controller sample rate, acknowledgement RTT, skipped analog samples, and the selected local ICE candidate type. This is diagnostic phone-to-agent latency, not game response time or input-to-TV latency.

ICE uses STUN only. TURN is deliberately disabled, and the phone controller has no WebSocket input fallback. If the mobile carrier/NAT cannot establish direct P2P, the controller reports the failure and keeps input disabled rather than relaying gamepad data through Render.

On Colab, the Cloud Chrome Gamepad API shim exposes the touch controller as a standard 17-button / four-axis virtual gamepad in the top-level Chromium page and embedded GeForce NOW frames. Native Linux devices are not created.

## 6. Authentication and session model

- TV access is protected by the configured browser password.
- The notebook agent authenticates with `RELAY_SECRET`.
- Phone pairing uses a six-digit PIN and rate limiting.
- The relay forwards data between the connected clients and the active agent.
- The current deployment is a single-relay-process, experimental session design. It is not a multi-tenant service with per-user isolated browser containers. Pairing state, active-agent state, and rate-limit counters are held in process memory; keep one Uvicorn worker and one relay instance unless shared state and routing are implemented.

Secrets belong in Render environment settings or notebook secret facilities. They must not be committed, placed in URLs, or printed in logs.

The current notebook browser adds Chromium's `--no-sandbox` flag only when its process runs as root. Non-root runs retain Chromium's normal sandbox. Root-run notebook environments still operate without the Chromium sandbox; treat loaded websites and the notebook runtime as mutually exposed trust domains.

## 7. Runtime and deployment boundaries

### Render relay

The Docker image runs a single Uvicorn worker. The Dockerfile does not provision a database, object store, or browser runtime. Do not assume session continuity across service restarts or availability guarantees from a free service plan.

### Notebook agent

The notebook runtime owns Chromium, the virtual display, capture, optional GPU encoding, and browser-side input injection. Colab/Kaggle runtimes can be interrupted or reclaimed. Restarting the Render service does not automatically restart an existing notebook agent, and updating Render does not update a running notebook process.

### Clients

The TV and phone clients are web pages. Actual behavior depends on the TV browser, codecs, MSE support, input APIs, device firmware, and network path.

## 8. Scaling considerations

The current topology is intentionally small and experimental. Scaling beyond one active session requires a separate design for:

- Per-session authentication and isolation.
- Agent registration, leases, and reconnect semantics.
- Routing and backpressure across multiple relay workers.
- Per-session resource quotas and abuse controls.
- Durable coordination/state or a defined replacement for in-memory state.
- Observability, incident response, and load testing.

Adding more Render instances alone would not make the current single-session state model multi-tenant.

## 9. Related documents

- [Threat model](THREAT_MODEL.md)
- [Security policy](SECURITY.md)
- [Roadmap](ROADMAP.md)
- [Maintainers](MAINTAINERS.md)
- [Contributing](CONTRIBUTING.md)
