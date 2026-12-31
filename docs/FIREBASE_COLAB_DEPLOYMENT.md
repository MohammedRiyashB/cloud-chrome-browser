# Firebase Hosting + Colab T4 deployment

This is the supported split deployment for Cloud Chrome:

- **Firebase Hosting:** static TV viewer, phone controller, and gamepad test frontend.
- **Google Colab T4:** the existing FastAPI relay, Chromium agent, NVIDIA capture/encoding, and audio runtime.
- **Cloudflare Quick Tunnel:** public HTTPS/WSS path from the Firebase pages to the Colab relay.

The existing Colab backend is intentionally unchanged. Firebase does not run Python, Chromium, FFmpeg, NVENC, or the agent.

## 1. Build the Firebase frontend

The canonical client sources remain at the repository root:

- `login.html` → `firebase/public/index.html`
- `controller.html` → `firebase/public/controller.html`
- `gamepad-test.html` → `firebase/public/gamepad-test.html`

The build script creates Firebase copies and injects a small adapter so browser WebSockets connect to the configured Colab backend instead of the Firebase hostname.

Run from the repository root:

```bash
python scripts/build_firebase_frontend.py
```

The committed Firebase pages can be checked for drift with:

```bash
python scripts/build_firebase_frontend.py --check
```

## 2. Start the existing Colab T4 backend

Run the repository's existing `colab_bootstrap.py` in a GPU-enabled Colab runtime. It starts the local relay, creates the Cloudflare Quick Tunnel, then launches the browser agent.

```python
%cd /content
!git clone https://github.com/MohammedRiyashB/cloud-chrome-browser.git
%cd /content/cloud-chrome-browser
!git fetch origin main
!git reset --hard origin/main
!python -u colab_bootstrap.py
```

Keep this Colab cell running. Copy the full **PUBLIC TV URL** printed by the bootstrap, for example:

```text
https://example-name.trycloudflare.com
```

Use the origin only. Do not add `/controller`, `/ws`, or `/healthz` to the configured value.

## 3. Configure the Firebase frontend

Set the current Colab tunnel origin and build the Firebase pages in one command:

```bash
python scripts/build_firebase_frontend.py --backend-url "https://example-name.trycloudflare.com"
```

The command updates `firebase/public/backend-config.js` and regenerates all three Firebase page copies. It validates that the value is a public HTTPS origin, with no path, query, or credentials. Rerun it after each Quick Tunnel hostname change.

This value is public connection metadata, not a credential. Never put `BROWSER_PASSWORD`, `RELAY_SECRET`, TURN credentials, service-account JSON, or other secrets in this file.

The adapter requires an HTTPS origin and converts the application routes to secure WebSockets:

| Frontend | Colab backend route |
|---|---|
| TV viewer | `wss://<tunnel>/ws` |
| Phone controller | `wss://<tunnel>/controller/ws` |
| Gamepad test pairing | `wss://<tunnel>/controller/ws` |
| Gamepad test diagnostics | `wss://<tunnel>/gamepad-test/ws` |

The phone controller remains on Firebase at `/controller`; only its WebSocket traffic goes to Colab.

## 4. Deploy Firebase Hosting

Install and authenticate the Firebase CLI once per clean environment:

```bash
npm install -g firebase-tools
firebase login --no-localhost
```

Then deploy the static frontend to the intended Firebase project:

```bash
python scripts/build_firebase_frontend.py --backend-url "https://example-name.trycloudflare.com"
firebase deploy --only hosting --project YOUR_FIREBASE_PROJECT_ID
```

No Firebase Admin SDK or service-account key is needed for this static Hosting deployment. The Firebase project must already have Hosting enabled.

## 5. Open the application

- TV: `https://YOUR_PROJECT_ID.web.app/`
- Phone controller: `https://YOUR_PROJECT_ID.web.app/controller`
- Gamepad test: `https://YOUR_PROJECT_ID.web.app/gamepad-test`

Enter the TV access password configured by the Colab bootstrap. The password is sent to the Colab relay over WSS. The agent's separate `RELAY_SECRET` stays inside Colab.

## 6. Restart and URL changes

Cloudflare Quick Tunnel hostnames are temporary. When Colab creates a different tunnel URL:

1. Copy the new `PUBLIC TV URL`.
2. Replace `backendUrl` in `firebase/public/backend-config.js`.
3. Redeploy Firebase Hosting.

The Firebase frontend URL stays the same; the backend URL changes. A named Cloudflare Tunnel with a domain you control is the route to a stable backend hostname.

If the Colab cell/runtime stops, the backend is offline even while Firebase Hosting continues serving the frontend. Start the Colab runtime again and update the Firebase backend URL if the tunnel hostname changed.

## 7. Security and operational boundaries

- Firebase Hosting contains only static public frontend files.
- Keep the Colab TV password and agent relay secret out of GitHub and Firebase files.
- The backend's existing password authentication, PIN pairing, and agent-secret authentication remain responsible for access control.
- The current backend is a single active relay/agent session with in-memory connection and pairing state. Do not scale it to multiple workers without a separate shared-state and routing design.
- The TV video transport remains the existing H.264/MSE stream over the relay WebSocket. The phone's WebRTC DataChannel is an optional input path with WebSocket fallback; do not assume direct P2P connectivity or guaranteed low latency.
- `/healthz` can be checked directly on the tunnel origin, e.g. `https://example-name.trycloudflare.com/healthz`. The Firebase page does not need cross-origin HTTP health polling; it detects availability through its authenticated WSS connection.

## 8. Backend compatibility

This Firebase deployment keeps the existing Colab backend files and routes intact. The build script modifies only generated Firebase copies of the browser pages. It does not patch `relay_server.py`, `colab_bootstrap.py`, `kaggle_agent.py`, or the GPU/streaming runtime.
