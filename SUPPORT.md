<div align="center">

<img src="https://img.shields.io/badge/Cloud_Chrome-Support_Center-172554?style=for-the-badge&logo=github&logoColor=white" alt="Cloud Chrome support center">
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/issues"><img src="https://img.shields.io/badge/Help-GitHub_Issues-8957e5?style=flat-square&logo=github" alt="GitHub issues"></a>
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/actions"><img src="https://img.shields.io/badge/Build-GitHub_Actions-2088ff?style=flat-square&logo=githubactions&logoColor=white" alt="GitHub Actions"></a>

# Cloud Chrome Support

**Firebase frontend · Colab T4 backend · Cloudflare Tunnel**

</div>

## Start here

| I need help with… | Best place to go |
|---|---|
| Firebase setup and deployment | [Firebase + Colab deployment guide](docs/FIREBASE_COLAB_DEPLOYMENT.md) |
| Colab GPU and browser startup | [README](README.md) and the notebook output |
| A reproducible bug | [Open a GitHub issue](https://github.com/MohammedRiyashB/cloud-chrome-browser/issues) |
| A security vulnerability | Follow [SECURITY.md](SECURITY.md) and report it privately |
| Contributing code or documentation | [CONTRIBUTING.md](CONTRIBUTING.md) |

## Understand the setup

~~~mermaid
flowchart TD
  TV["TV browser"] --> FB["Firebase Hosting<br/>TV frontend"]
  PHONE["Phone browser"] --> FBP["Firebase Hosting<br/>Phone controller"]
  FB --> CFG["backend-config.js<br/>Colab tunnel origin"]
  FBP --> CFG
  CFG -->|"WSS"| TUNNEL["Cloudflare Quick Tunnel"]
  TUNNEL --> RELAY["Colab T4<br/>FastAPI relay"]
  AGENT["Colab browser agent"] <-->|"local authenticated WebSocket"| RELAY
  AGENT --> CHROME["Playwright Chromium"]
  CHROME --> STREAM["Xvfb + FFmpeg + NVENC"]
  STREAM --> RELAY
  RELAY --> TV
~~~

- **Firebase Hosting** serves only the static browser pages.
- **Cloudflare Tunnel** exposes the current Colab relay through HTTPS/WSS.
- **Colab T4** runs the existing relay and browser agent, including Chromium, capture, NVENC, and audio.
- The backend's TV password, pairing PIN, and agent secret remain in the existing Colab backend.

## Quick troubleshooting

| Symptom | What to check |
|---|---|
| Firebase page does not load | Confirm the Firebase Hosting deployment completed and open the correct *.web.app URL. |
| Page says backend URL is not configured | Set **backendUrl** in **firebase/public/backend-config.js** to the current HTTPS tunnel origin, rebuild the Firebase pages, and redeploy Hosting. |
| TV reports WebSocket/network error | Verify the current tunnel URL is still active and check the health endpoint at the tunnel origin plus **/healthz**. The frontend must use **wss://** to connect from Firebase HTTPS. |
| DNS_PROBE_FINISHED_NXDOMAIN | The Quick Tunnel hostname may be stale or its process has stopped. Use the newest PUBLIC TV URL printed by the active Colab bootstrap; do not keep using an older tunnel hostname. |
| Backend health is 200 but agent is offline | Check the Colab cell for **runtime ready** and confirm **agent_connected** and **agent_ready** in **/healthz**. |
| TV password is rejected | Enter the exact **BROWSER_PASSWORD** set by the Colab bootstrap. It is separate from **RELAY_SECRET**. |
| Phone PIN is rejected | Reconnect the TV first, then enter the newest six-digit PIN shown on the TV. |
| Black screen or playback error | Confirm Colab reports NVIDIA EGL/OpenGL and NVENC readiness, then check TV H.264/MSE support. The video transport remains H.264/MSE. |
| Gamepad input is ignored | Confirm the phone is paired to the active TV session. Check the Colab log for native uinput versus browser Gamepad API fallback and test the target game/browser. |
| Video is delayed or stutters | Try 720p30, reduce competing network traffic, and check the Colab/network logs. Internet latency cannot be removed by a setting. |
| Firebase works but the browser backend is offline | Firebase Hosting can remain available while Colab stops. Restart the Colab runtime and refresh the backend URL if the tunnel hostname changes. |

## Tunnel and endpoint rules

The Colab bootstrap prints a **PUBLIC TV URL** such as **https://example-name.trycloudflare.com**. For Firebase, this is the backend origin in **backend-config.js**; it is not the main website link.

The Firebase frontend connects to these existing backend routes:

| Route | Used by |
|---|---|
| **/ws** | TV authentication, video and browser input |
| **/controller/ws** | Phone PIN pairing and gamepad input |
| **/gamepad-test/ws** | Gamepad test diagnostics |
| **/healthz** | Backend runtime status |
| **/agent** | Colab agent authentication |

Quick Tunnel URLs are temporary. When the hostname changes, update the config file and redeploy Firebase Hosting. A named Cloudflare Tunnel with a domain you own is required for a stable backend URL.

## What to include in a bug report

1. **Environment:** TV model/browser or phone/browser, operating system, and whether the backend uses a Colab T4 runtime.
2. **Version:** release tag or commit SHA.
3. **Expected result:** what should happen.
4. **Actual result:** what happened, including the exact visible error.
5. **Reproduction steps:** the shortest sequence that produces the problem.
6. **Redacted diagnostics:** relevant timestamps, /healthz output, and notebook errors.

Before opening an issue, search existing [GitHub issues](https://github.com/MohammedRiyashB/cloud-chrome-browser/issues).

## Protect your session

Never publish:

- **BROWSER_PASSWORD** or **RELAY_SECRET**.
- TURN credentials, Firebase CLI credentials, or service-account keys.
- Active six-digit pairing PINs.
- Private notebook URLs, cookies, tokens, or unredacted logs.

If a secret may have been exposed, rotate it with the relevant provider and restart the affected runtime. For suspected vulnerabilities, use the private process in [SECURITY.md](SECURITY.md).

## Compatibility and support limits

Cloud Chrome is experimental. It is not an official NVIDIA GeForce NOW client or certified Smart TV application.

- Firebase is static hosting; it does not keep Colab alive.
- Colab sessions and GPU allocations can be interrupted.
- The current backend is a single active relay/agent session, not a multi-tenant production fleet.
- The phone WebRTC input path is optional and may fall back to WebSocket.
- Configured resolution and FPS are targets, not guaranteed displayed rates.
- Device codecs, DRM, controller recognition, and network quality must be tested on the target hardware.

## Related documentation

- [README](README.md) — architecture and quick start.
- [Firebase + Colab deployment](docs/FIREBASE_COLAB_DEPLOYMENT.md) — full deployment steps.
- [Architecture](ARCHITECTURE.md) — data flows and service boundaries.
- [Roadmap](ROADMAP.md) — current milestones and known constraints.
- [Security policy](SECURITY.md) — private vulnerability reporting.
