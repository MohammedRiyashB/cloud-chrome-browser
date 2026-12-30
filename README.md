# Cloud Chrome

A cloud-hosted Google Chrome desktop streamed to a browser. The TV entry page uses plain HTML/CSS/ES5 JavaScript and a legacy noVNC 1.0.0 client to support older Samsung Smart TV browser engines.

## Samsung TV compatibility target

The Samsung UA32T4310 is a 2020 model. Samsung's web-engine table maps 2020 Tizen 5.5 TVs to Chromium M69. The current noVNC client requires Chrome 89, so this project uses the Lenovo noVNC 1.0.0 fork, whose documented minimum is Chrome 49. The TV UI intentionally avoids modern JavaScript syntax and large frontend frameworks.

## Architecture

- Google Chrome Stable runs inside a Linux x86_64 Docker container.
- Xvfb + Fluxbox provide a virtual 1366x768 desktop.
- x11vnc provides the local VNC server, bound to loopback only.
- websockify exposes VNC over WebSocket only on loopback.
- Nginx serves the TV-compatible launcher and the legacy noVNC client over HTTPS.
- Nginx HTTP Basic Authentication protects the launcher, assets and WebSocket endpoint.

## Render deployment

- Runtime: Docker
- Region: Singapore
- Health check: /healthz
- Required environment variables: BROWSER_USER and BROWSER_PASSWORD
- Recommended screen: SCREEN_WIDTH=1366, SCREEN_HEIGHT=768

A paid instance with at least 2 CPU / 4 GB RAM is recommended for a smoother session. The Free plan can sleep and may be constrained by memory/CPU. A persistent disk mounted at /config is needed to retain Chrome profile data across restarts and deploys.

## Features and limitations

This is a real remote Chrome desktop, not Chrome installed on the TV. Chrome's pages, tabs and browser engine run on the Render server, while the TV displays the desktop and sends remote-control input. Some websites may still block outdated TV browsers or remote desktops. DRM-protected video, hardware acceleration, downloads, device APIs and some extensions may be limited. Google Chrome Sync is not enabled. This is a single shared browser session.

The VNC TCP port is not publicly exposed; remote access is routed through Nginx's authenticated HTTPS WebSocket endpoint.

## License notes

The noVNC client is based on the Lenovo noVNC 1.0.0 fork and is distributed under MPL-2.0. Google Chrome is installed from Google's official Linux Stable package repository.
