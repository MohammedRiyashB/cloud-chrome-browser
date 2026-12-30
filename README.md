# GeForce NOW Cloud Browser

A dedicated remote Chromium session for opening NVIDIA GeForce NOW and streaming its desktop to a browser/TV using noVNC.

## How it works
1. Render runs Chromium inside Xvfb.
2. Chromium opens https://play.geforcenow.com/mall/ at startup.
3. x11vnc + websockify stream the desktop to the website.
4. The existing TV-friendly noVNC viewer and modern noVNC viewer route user input back to Chromium.

## Render environment
Required:
- BROWSER_USER (defaults to browser)
- BROWSER_PASSWORD (required; set a strong password)

Optional:
- SCREEN_WIDTH (defaults to 1366)
- SCREEN_HEIGHT (defaults to 768)

The service listens on PORT (Render supplies this) and exposes /healthz.

## Important compatibility and performance notes
This is a Linux Chromium desktop running on Render, not an Android device or a native NVIDIA app. NVIDIA's browser support matrix can change and may reject unsupported Linux browser/platform combinations. The current Render Free service has no dedicated GPU; Chromium uses software rendering (SwiftShader). Remote desktop streaming adds another encode/decode and network hop, so low-latency GeForce NOW gameplay is not guaranteed. This project is an integration prototype, not a claim of NVIDIA certification.

For best results, test the NVIDIA sign-in and game launch flow first. If NVIDIA blocks the Linux browser or the software-rendered stream is too slow, the reliable fix is a supported local Android/Chrome device or a GPU-enabled remote host—not a website-only compatibility switch.
