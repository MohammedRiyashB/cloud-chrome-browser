# Cloud Chrome

A remotely hosted Google Chrome desktop streamed to modern browsers using noVNC. Designed for Android browsers and Samsung Smart TV browsers.

## Architecture

- Google Chrome Stable (Linux x86_64) runs inside the container.
- Xvfb + Fluxbox provide a virtual desktop.
- x11vnc + websockify stream the desktop over WebSocket.
- Nginx serves noVNC and protects the browser with HTTP Basic Authentication.

## Deploy on Render

1. Create a **Docker Web Service** from this repository.
2. Use region **Singapore** for users in India.
3. Set a paid instance with at least **2 CPU / 4 GB RAM** for a usable browser session. Free instances may sleep, run out of memory, or be too slow for interactive desktop streaming.
4. Set environment variables:
   - `BROWSER_USER`: a username, e.g. `browser`
   - `BROWSER_PASSWORD`: a long, unique password
   - `SCREEN_WIDTH`: optional, default `1600`
   - `SCREEN_HEIGHT`: optional, default `900`
5. Health check path: `/healthz`.
6. Deploy. Open the service URL and sign in with the Basic Auth credentials.

## Persistence

The Chrome profile is stored in `/config/chrome`. It survives container restarts only when a persistent disk is mounted at `/config`. Without a disk, browser data can be lost on redeploy/restart. Add a Render persistent disk before relying on saved logins, bookmarks, history, or cookies.

## Important limitations

This is a real remote Google Chrome desktop, not a local Chrome installation. Browser rendering and execution happen on the Render server; the website streams the screen and forwards input. Extensions, downloads, media playback, hardware acceleration, DRM-protected services, Google account sync, and some device APIs may be limited by the Linux container, remote desktop, or website restrictions. This is a single shared browser session; do not use it for sensitive accounts until you have configured your own credentials and persistence.
