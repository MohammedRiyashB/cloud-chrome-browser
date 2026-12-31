# Cloud Chrome roadmap

Cloud Chrome is an experimental remote Chromium system with a split deployment: Firebase Hosting publishes the static TV/phone clients, while a Google Colab T4 runtime runs the existing relay and browser agent. A Cloudflare Quick Tunnel provides the public HTTPS/WSS path between them.

## Current baseline

- [x] Playwright Chromium agent for Colab notebook runtimes.
- [x] NVIDIA EGL/OpenGL verification and NVIDIA-only Chromium rendering.
- [x] NVIDIA H.264 NVENC startup probe and H.264/MSE viewer transport.
- [x] PulseAudio capture and browser Gamepad API fallback.
- [x] TV password authentication, short-lived phone pairing PIN, and agent-secret authentication.
- [x] Firebase Hosting configuration for static TV, phone controller, and gamepad test pages.
- [x] Frontend build adapter that directs Firebase-hosted clients to the current Colab tunnel over WSS.
- [x] CI checks for generated Firebase pages, browser JavaScript, Python modules, and relay/input contracts.

## Next priorities

### 1. Stable backend endpoint
- [ ] Replace the temporary Quick Tunnel hostname with a named Cloudflare Tunnel and an operator-owned domain.
- [ ] Automate endpoint publication/config refresh without putting backend secrets in the frontend.
- [ ] Add a deployment smoke test covering Firebase page load, WSS upgrade, TV authentication, and controller PIN pairing.

### 2. Streaming and input validation
- [ ] Test H.264/MSE playback on representative Android TV, Google TV, and desktop browsers.
- [ ] Measure capture-to-display latency and sustained bitrate on real network paths.
- [ ] Validate WebRTC DataChannel behavior with and without TURN; retain WebSocket fallback.
- [ ] Add reconnect tests for Colab runtime interruption and Quick Tunnel replacement.

### 3. Security and reliability
- [ ] Add explicit WebSocket Origin allowlisting for configured Firebase Hosting domains.
- [ ] Review public diagnostic endpoint exposure and rate limits.
- [ ] Add session-scoped authentication and stronger isolation before supporting multiple users.
- [ ] Document a practical secret rotation procedure for TV passwords and agent tokens.

### 4. Operations
- [ ] Add structured Colab logs for tunnel lifecycle, relay connection, agent readiness, and viewer backpressure.
- [ ] Add clear operator-facing states for frontend configured / backend offline / agent not ready.
- [ ] Test recovery after browser-agent restart without changing the backend session contract.

## Known constraints

- Colab runtimes can be reclaimed or disconnected; Firebase Hosting being online does not keep the browser backend alive.
- Quick Tunnel hostnames are temporary. A hostname change requires updating \`firebase/public/backend-config.js\` and redeploying Hosting.
- The current backend is a single active relay/agent session with in-memory state. Multiple workers or replicas require shared coordination and session routing.
- The current phone WebRTC path is optional; direct P2P connectivity and low latency are not guaranteed.
- The project is experimental, not a production multi-tenant or 24/7 cloud-browser service.
