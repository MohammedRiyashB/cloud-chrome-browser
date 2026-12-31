<div align="center">

# CLOUD CHROME

### Firebase-hosted TV frontend · Colab T4 browser backend

A cloud Chromium session for the big screen, with a paired phone gamepad.

</div>

## Current deployment architecture

**Firebase Hosting serves the frontend. Google Colab T4 runs the existing backend. Cloudflare Tunnel connects them.** The Colab relay and browser-agent implementation are kept as-is; the Firebase build creates separate static client copies that connect to the Colab tunnel over secure WebSockets.

| Component | Responsibility |
|---|---|
| Firebase Hosting | TV viewer, phone controller, gamepad test page, static runtime config |
| Google Colab T4 | Existing FastAPI relay, Playwright Chromium, Xvfb capture, NVIDIA NVENC, PulseAudio, gamepad agent |
| Cloudflare Quick Tunnel | Public HTTPS/WSS endpoint to the Colab relay |
| TV browser | H.264/MSE playback, keyboard/mouse/touch, optional physical Gamepad API |
| Phone browser | PIN-paired virtual 17-button/four-axis controller |

\`\`\`mermaid
flowchart TD
  TV["TV browser"] --> FB["Firebase Hosting<br/>index.html"]
  PHONE["Phone browser"] --> FBC["Firebase Hosting<br/>controller.html"]
  LAB["Gamepad test page"] --> FBL["Firebase Hosting<br/>gamepad-test.html"]
  FB --> CFG["backend-config.js<br/>Colab HTTPS origin"]
  FBC --> CFG
  FBL --> CFG
  CFG -->|"WSS /ws · /controller/ws · /gamepad-test/ws"| TUNNEL["Cloudflare Quick Tunnel"]
  TUNNEL --> RELAY["Colab FastAPI relay<br/>127.0.0.1:8765"]
  AGENT["Colab browser agent<br/>authenticated /agent socket"] <-->|"local WSS"| RELAY
  AGENT --> CHROME["Playwright Chromium<br/>GeForce NOW / browser"]
  CHROME --> CAPTURE["Xvfb + FFmpeg x11grab"]
  CAPTURE --> NVENC["NVIDIA T4 NVENC H.264"]
  NVENC --> RELAY
  RELAY -->|"H.264 / MSE bytes"| TV
  PHONE -->|"PIN + gamepad state"| RELAY
\`\`\`

### Data paths

- **Video/audio:** Colab agent → existing relay → TV's \`/ws\` connection using the existing H.264/MSE stream.
- **Phone controls:** Firebase phone page → \`/controller/ws\` → existing relay → Colab agent.
- **Optional direct input:** the phone page can negotiate a WebRTC DataChannel for gamepad input. WebSocket input remains the fallback. Direct P2P connectivity and low latency are not guaranteed.
- **Agent control:** the Colab agent authenticates to the local relay with \`RELAY_SECRET\`; this secret is not sent to Firebase.

## Firebase frontend

The canonical browser pages remain in the repository root. The build script copies them into the Firebase Hosting public directory and changes only the Firebase copies to use the configured Colab WSS endpoint.

| Canonical source | Firebase Hosting page |
|---|---|
| \`login.html\` | \`firebase/public/index.html\` |
| \`controller.html\` | \`firebase/public/controller.html\` |
| \`gamepad-test.html\` | \`firebase/public/gamepad-test.html\` |

Build or verify the generated pages:

\`\`\`bash
python scripts/build_firebase_frontend.py
python scripts/build_firebase_frontend.py --check
\`\`\`

Firebase Hosting configuration is in \`firebase.json\`. It publishes only \`firebase/public\`; Python files, the Colab agent, and backend source are not deployed to Firebase.

Full setup guide: [Firebase Hosting + Colab T4 deployment](docs/FIREBASE_COLAB_DEPLOYMENT.md).

## Start the Colab T4 backend

Use a GPU runtime in Google Colab and run:

\`\`\`python
%cd /content
!git clone https://github.com/MohammedRiyashB/cloud-chrome-browser.git
%cd /content/cloud-chrome-browser
!git fetch origin main
!git reset --hard origin/main
!python -u colab_bootstrap.py
\`\`\`

The existing bootstrap installs/checks the agent dependencies, starts the local relay and Cloudflare Quick Tunnel, then launches the Colab browser agent. It prints a **PUBLIC TV URL** such as:

\`\`\`text
https://example-name.trycloudflare.com
\`\`\`

Keep the startup cell running. Do not use the tunnel URL as the main website address; it is the backend endpoint for Firebase.

## Connect Firebase to the current Colab session

Edit \`firebase/public/backend-config.js\` and set the current tunnel origin:

\`\`\`javascript
window.CLOUD_CHROME_CONFIG = Object.freeze({
  backendUrl: "https://example-name.trycloudflare.com"
});
\`\`\`

Use the origin only: no \`/controller\`, \`/ws\`, or \`/healthz\` suffix. The frontend adapter converts its routes to WSS.

Deploy:

\`\`\`bash
npm install -g firebase-tools
firebase login --no-localhost
python scripts/build_firebase_frontend.py
firebase deploy --only hosting --project YOUR_FIREBASE_PROJECT_ID
\`\`\`

Open the Firebase Hosting URL:

- TV viewer: \`https://YOUR_PROJECT_ID.web.app/\`
- Phone controller: \`https://YOUR_PROJECT_ID.web.app/controller\`
- Gamepad test: \`https://YOUR_PROJECT_ID.web.app/gamepad-test\`

The phone controller stays on the Firebase domain; its controller WebSocket connects to Colab.

## Session changes

Cloudflare Quick Tunnel hostnames are temporary. If Colab restarts and prints a different tunnel URL:

1. Replace \`backendUrl\` in \`firebase/public/backend-config.js\`.
2. Run \`python scripts/build_firebase_frontend.py\`.
3. Redeploy Firebase Hosting.

The Firebase frontend URL does not need to change. A named Cloudflare Tunnel with a domain you own is required for a stable backend hostname.

## Security

- \`backend-config.js\` is public and contains only the backend origin.
- Never commit \`BROWSER_PASSWORD\`, \`RELAY_SECRET\`, TURN credentials, Firebase service-account JSON, or other secrets.
- The TV password and agent secret remain in the Colab runtime. Keep them separate.
- \`.firebaserc\`, Firebase CLI state, and local debug logs are ignored by Git.
- The existing backend password authentication, PIN pairing, and agent-secret authentication remain in force.

## Operational limits

- Firebase Hosting serves static files; it does not run Chromium, Python, FFmpeg, NVENC, or the agent.
- Colab must remain active. When the runtime stops, Firebase still loads but the backend session is offline.
- The current backend is a single active relay/agent session with in-memory connection and pairing state. Do not add multiple Uvicorn workers or multiple relay replicas without designing shared state and session routing.
- The tunnel is a public network entry point. Use a strong TV access password and keep the Colab runtime private.
- The TV's ability to play H.264/MSE and the quality of the connection depend on its browser and network. Configured resolution/FPS are targets, not guaranteed delivered rates.

## Existing backend routes

| Route | Purpose |
|---|---|
| \`/healthz\` | Backend runtime health metadata |
| \`/agent\` | Authenticated Colab browser-agent WebSocket |
| \`/ws\` | TV login, video and browser input |
| \`/controller/ws\` | Phone PIN pairing, gamepad input and WebRTC signaling |
| \`/gamepad-test/ws\` | Gamepad test diagnostics |

The backend route implementation is unchanged by the Firebase frontend build.

## Repository map

| Path | Responsibility |
|---|---|
| \`relay_server.py\` | Existing FastAPI relay backend |
| \`colab_bootstrap.py\` | Existing Colab runtime launcher and tunnel startup |
| \`kaggle_agent.py\` | Existing Playwright/Chromium agent |
| \`server.py\`, \`gpu_runtime.py\` | Browser and NVIDIA GPU runtime |
| \`nvenc_stream.py\` | H.264/NVENC streaming helpers |
| \`login.html\`, \`controller.html\`, \`gamepad-test.html\` | Canonical browser client sources |
| \`scripts/build_firebase_frontend.py\` | Generates Firebase-specific client copies |
| \`firebase.json\` | Firebase Hosting configuration |
| \`firebase/public/backend-config.js\` | Public Colab endpoint setting |
| \`firebase/public/backend.js\` | HTTPS-to-WSS endpoint adapter |
| \`docs/FIREBASE_COLAB_DEPLOYMENT.md\` | Full deployment procedure |
| \`tests/\` | Backend, input, and Firebase frontend tests |

## Validation

\`\`\`bash
python scripts/build_firebase_frontend.py --check
python -m unittest discover -s tests -v
python tests/check_frontend_js.py
\`\`\`

GitHub Actions also checks Python compilation, browser JavaScript syntax, generated Firebase page drift, dependency consistency, and relay/input tests.
