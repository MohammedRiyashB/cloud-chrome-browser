# Cloud Chrome

A cloud-hosted Google Chrome desktop streamed to browsers, with a legacy-friendly login page for Samsung Tizen TVs.

## Samsung TV compatibility
The supplied Samsung television reports TizenBrowser 3.5.10100. For 2020 Samsung TVs, Samsung lists Tizen 5.5 with Chromium M69. This project uses a simple HTML form, ES5-style login check, a legacy noVNC 1.0.0 viewer and a 1366x768 remote desktop. Newer noVNC releases list Chrome 89 as their current minimum and are not suitable for M69.

## Architecture
- Google Chrome Stable runs on Linux x86_64 inside Render Docker.
- Xvfb + Fluxbox provide a 1366x768 virtual desktop.
- x11vnc and websockify bind only to 127.0.0.1.
- Nginx publishes HTTPS and WebSocket proxying.
- A small Python login service verifies BROWSER_USER/BROWSER_PASSWORD and issues a signed, HttpOnly, Secure session cookie.
- The same cookie protects the viewer files and WebSocket connection.

## Render
Set BROWSER_USER, BROWSER_PASSWORD, SCREEN_WIDTH=1366 and SCREEN_HEIGHT=768. Health check is /healthz. A paid instance with at least 2 CPU / 4 GB RAM is recommended; Free instances may sleep and may be too slow. Mount a persistent disk at /config to keep browser profile data between restarts.

## Limitations
This is a remote Chrome desktop, not a browser engine installed on the TV. Remote display/input streaming depends on the TV's old WebSocket, canvas and keyboard handling. DRM media, hardware acceleration, Chrome Sync, extensions and some device APIs may be limited. Compatibility must be verified on the actual TV hardware.
