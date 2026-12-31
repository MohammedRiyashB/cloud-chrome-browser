# Cloud Chrome architecture

## 1. Deployment model

Cloud Chrome uses a split deployment:

1. **Firebase Hosting** publishes the static TV viewer, phone controller, and gamepad test pages.
2. **Google Colab T4** runs the existing FastAPI relay and browser agent in the same notebook runtime.
3. **Cloudflare Quick Tunnel** exposes the Colab relay through a temporary public HTTPS/WSS origin.
4. The Firebase pages read the public backend origin from \`firebase/public/backend-config.js\` and connect directly to the Colab routes.

The Colab backend is intentionally unchanged by the Firebase frontend upgrade. The build process generates separate copies of the root HTML pages and patches only their WebSocket destinations.

## 2. Logical topology

\`\`\`mermaid
flowchart TD
  subgraph CLIENTS["Client devices"]
    TV["TV browser"]
    PHONE["Phone browser"]
    LAB["Gamepad test browser"]
  end
  subgraph FIREBASE["Firebase Hosting · static frontend only"]
    HOME["index.html"]
    CONTROLLER["controller.html"]
    TEST["gamepad-test.html"]
    CONFIG["backend-config.js + backend.js"]
  end
  subgraph EDGE["Public network edge"]
    CF["Cloudflare Quick Tunnel<br/>HTTPS / WSS"]
  end
  subgraph COLAB["Google Colab T4 runtime"]
    RELAY["FastAPI relay<br/>127.0.0.1:8765"]
    AGENT["Authenticated browser agent"]
    CHROME["Playwright Chromium"]
    DISPLAY["Xvfb + FFmpeg x11grab"]
    NVENC["NVIDIA T4 NVENC · H.264"]
    AUDIO["PulseAudio monitor"]
  end

  TV --> HOME
  PHONE --> CONTROLLER
  LAB --> TEST
  HOME --> CONFIG
  CONTROLLER --> CONFIG
  TEST --> CONFIG
  CONFIG -->|"WSS endpoints"| CF
  CF --> RELAY
  AGENT <-->|"local authenticated WebSocket"| RELAY
  AGENT --> CHROME
  CHROME --> DISPLAY
  DISPLAY --> NVENC
  AUDIO --> NVENC
  NVENC --> RELAY
  RELAY -->|"H.264/MSE stream"| TV
  PHONE -->|"PIN + controller state"| RELAY
  LAB -->|"test input + diagnostics"| RELAY
\`\`\`

## 3. Frontend / backend boundaries

### Firebase Hosting

Publishes only \`firebase/public\`:

| File | Purpose |
|---|---|
| \`index.html\` | TV password screen, H.264/MSE player, keyboard/mouse/touch and TV Gamepad API |
| \`controller.html\` | Phone PIN-pair screen and virtual gamepad |
| \`gamepad-test.html\` | Controller map, input comparison and diagnostics |
| \`backend-config.js\` | Public HTTPS origin for the current Colab tunnel |
| \`backend.js\` | Validates the HTTPS origin and builds WSS route URLs |
| \`404.html\` | Static missing-page response |

Firebase Hosting does not run the Python backend, Chromium, FFmpeg, or NVIDIA encoder.

### Colab T4

The existing Colab runtime remains responsible for:

- FastAPI relay and WebSocket lifecycle.
- Colab browser agent authentication.
- Playwright Chromium and GeForce NOW browser session.
- Xvfb display capture through FFmpeg \`x11grab\`.
- NVIDIA EGL/OpenGL rendering validation and H.264 NVENC encoding.
- PulseAudio capture and the gamepad bridge.
- Existing password, pairing PIN, and relay-secret checks.

The Firebase integration does not patch \`relay_server.py\`, \`colab_bootstrap.py\`, \`kaggle_agent.py\`, \`server.py\`, or the GPU/streaming runtime.

## 4. WebSocket route contract

Firebase page → Colab backend route:

| Firebase client | Colab route | Purpose |
|---|---|---|
| TV \`index.html\` | \`/ws\` | TV authentication, H.264 stream and browser input |
| Phone \`controller.html\` | \`/controller/ws\` | PIN pairing, controller state, optional WebRTC signaling |
| Gamepad test | \`/controller/ws\` | Optional PIN-paired test controller |
| Gamepad test | \`/gamepad-test/ws\` | Diagnostics messages |

The Firebase adapter requires an HTTPS backend origin and emits WSS URLs. It does not derive the backend from \`location.host\`, because that would incorrectly point WebSockets back to Firebase.

The Colab agent uses the local relay endpoint and authenticates separately with \`RELAY_SECRET\`.

## 5. Video and input flows

### TV video/audio

1. The Colab agent starts Chromium and reports readiness to the relay.
2. FFmpeg captures the virtual display with \`x11grab\`.
3. NVIDIA NVENC encodes H.264.
4. The relay forwards the existing H.264/MSE data through the TV's \`/ws\` connection.
5. The Firebase TV page appends the incoming MP4 fragments to Media Source Extensions.

Video is not transported using the controller's WebRTC DataChannel. The configured resolution and frame rate are targets, not guarantees of end-to-end playback.

### Phone gamepad

1. The phone page connects to \`/controller/ws\` and submits the six-digit TV pairing PIN.
2. The relay validates the PIN and pairs the controller with the active viewer session.
3. Controller state uses the existing 17-button/four-axis gamepad contract.
4. WebRTC DataChannel input is optional; the page falls back to WebSocket input when that path cannot connect.

The current ICE setup does not guarantee a direct peer path. TURN is optional and must be configured on the backend; STUN-only connectivity can fail on restrictive networks.

## 6. Firebase build and configuration

Canonical source pages remain in the repository root:

- \`login.html\` → \`firebase/public/index.html\`
- \`controller.html\` → \`firebase/public/controller.html\`
- \`gamepad-test.html\` → \`firebase/public/gamepad-test.html\`

Generate them with:

\`\`\`bash
python scripts/build_firebase_frontend.py
\`\`\`

Check committed output:

\`\`\`bash
python scripts/build_firebase_frontend.py --check
\`\`\`

Set \`backendUrl\` in \`firebase/public/backend-config.js\` to the current HTTPS Cloudflare Tunnel origin. This is public connection metadata. Passwords and backend secrets must never be placed there.

Firebase project selection is local CLI state and must not be committed. Deploy only Hosting:

\`\`\`bash
firebase deploy --only hosting --project YOUR_FIREBASE_PROJECT_ID
\`\`\`

## 7. Colab session lifecycle

The current \`colab_bootstrap.py\` starts the local relay, launches a Cloudflare Quick Tunnel, prints the public URL, then launches the browser agent. Keep that Colab cell active.

Quick Tunnel hostnames are temporary. If Colab restarts and the hostname changes, update \`backend-config.js\` and redeploy Firebase Hosting. The Firebase website hostname remains stable.

A named Cloudflare Tunnel with a domain under the operator's control is the appropriate next step for a stable backend origin. It is not assumed by this configuration.

## 8. Security model

- Firebase Hosting is public static hosting. Its config contains only the backend origin.
- \`BROWSER_PASSWORD\` protects TV viewer access at the existing backend.
- \`RELAY_SECRET\` authenticates the Colab agent to the relay.
- The phone uses the existing short-lived PIN pairing and rate limiting.
- Keep Firebase CLI state, local project identifiers, service-account files, and runtime secrets out of Git.
- The public tunnel is an entry point to the Colab relay. Use a strong TV password and stop the runtime when not in use.

## 9. Scaling and reliability limits

The existing relay keeps agent, viewer, controller, pairing, and rate-limit state in process memory. It is a single active session design. Adding workers or replicas without shared state and session routing can break pairing and streaming.

Colab runtimes can be interrupted or reclaimed. Firebase Hosting can remain available while the Colab backend is offline. Quick Tunnels are temporary and do not provide a fixed hostname or an uptime guarantee.

The existing implementation's relay routes and backend processes are preserved; the Firebase work changes only static client packaging, endpoint selection, deployment config, documentation, and validation.
