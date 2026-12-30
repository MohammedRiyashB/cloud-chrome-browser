# Cloud Chrome Architecture

## 1. Scope

Cloud Chrome runs Chromium in a notebook runtime and relays the resulting browser session to a TV-facing web client. A paired phone can send browser-level input through the same relay.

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
    CAPTURE["CDP page capture<br/>or optional display capture"]
    ENCODE["FFmpeg<br/>NVENC H.264 or JPEG"]
    INPUT["Gamepad API injection<br/>and browser input"]
  end
  TV <-->|HTTPS / WSS| RELAY
  PHONE <-->|PIN pairing / WSS| RELAY
  RELAY <-->|authenticated WSS| AGENT
  AGENT --> CHROME
  CHROME --> CAPTURE --> ENCODE --> AGENT --> RELAY
  RELAY --> TV
  PHONE --> RELAY --> INPUT --> CHROME
```

This is a logical view; it is not a deployment diagram for a horizontally scaled service.

## 3. Repository components

| Path | Responsibility |
|---|---|
| `relay_server.py` | FastAPI relay process used by the Docker image. |
| `Dockerfile` | Builds the lightweight Python 3.12 relay container. |
| `requirements-relay.txt` | Relay runtime dependencies. |
| `kaggle_agent.py` | Notebook-side Playwright/Chromium agent and relay connection. |
| `nvenc_stream.py` | Optional hardware-encoder path and stream helpers. |
| `requirements.txt` | Notebook/agent Python dependencies. |
| `login.html` | TV viewer/login experience served by the relay. |
| `viewer.html` | TV stream viewer client. |
| `controller.html` | Phone touch controller. |
| `tests/` | Contract, relay integration, and frontend syntax checks. |

The production Dockerfile installs `requirements-relay.txt`, copies the relay and its client pages, exposes port `10000`, and starts one Uvicorn worker. The notebook agent is launched separately.

## 4. Network interfaces

| Interface | Purpose | Trust requirement |
|---|---|---|
| `/` | TV entry/login interface | TV access authentication |
| `/ws` | TV video and browser-input WebSocket | Authenticated TV session |
| `/controller` | Phone controller page | Pairing required before control |
| `/controller/ws` | Phone pairing and controller messages | Short-lived six-digit pairing PIN |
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

1. The agent captures the Chromium page through the CDP page-capture path by default.
2. Full virtual-display capture is an opt-in mode, not the default.
3. If the runtime exposes a usable NVIDIA encoder and the encode probe succeeds, the agent can use H.264/NVENC and fragmented MP4.
4. Otherwise, the agent can use the JPEG compatibility path.
5. The relay forwards frames/data to the TV client.
6. The Auto profile starts at 720p60 and may step down to 720p30 in response to MSE playback-buffer and relay-backpressure signals. It does not directly measure raw internet bandwidth.

The capture FPS and resolution are targets, not guaranteed delivered or displayed rates.

### 5.3 Input and controller delivery

The TV can send normal browser input events through the relay. The phone controller sends button/axis state after pairing. The agent injects the state into Chromium using a browser-level Gamepad API implementation.

This does not create a physical USB/Bluetooth HID device or native XInput controller. A successful browser-side Gamepad API signal does not prove that a cloud-gaming website or game will recognise the controller.

## 6. Authentication and session model

- TV access is protected by the configured browser password.
- The notebook agent authenticates with `RELAY_SECRET`.
- Phone pairing uses a six-digit PIN and rate limiting.
- The relay forwards data between the connected clients and the active agent.
- The current deployment is a single-relay-process, experimental session design. It is not a multi-tenant service with per-user isolated browser containers.

Secrets belong in Render environment settings or notebook secret facilities. They must not be committed, placed in URLs, or printed in logs.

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
