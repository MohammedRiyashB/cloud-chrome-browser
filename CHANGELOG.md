# Changelog

## [Unreleased]

- Added Firebase Hosting as the static frontend deployment for the TV viewer, phone controller, and gamepad test page.
- Added a generated Firebase client build and HTTPS-to-WSS adapter so all frontend WebSocket routes target the current Colab Cloudflare Tunnel origin.
- Documented Firebase Hosting + Colab T4 deployment, runtime URL refresh, static-hosting boundaries, and secret handling.
- Added Firebase frontend configuration tests and CI checks for generated-page drift and adapter JavaScript syntax.
- Kept the existing Colab relay, bootstrap, agent, GPU, audio, and streaming backend source unchanged.

- Enforced NVIDIA-only Chromium rendering: probe a real NVIDIA EGL/OpenGL context, select the NVIDIA surfaceless EGL environment, enable GPU rendering, and fail closed if Chromium WebGL reports SwiftShader or any non-NVIDIA renderer.
- Added Chromium GPU-process adapter diagnostics and automatic discovery of the Colab `/usr/lib64-nvidia` driver-library directory.
- Require a successful real NVIDIA H.264 NVENC encode probe before starting Chromium; removed all software-renderer fallback opt-ins.

- Removed CDP image-frame capture and switched to direct Xvfb `x11grab` capture encoded by NVIDIA H.264 NVENC.
- Enforced H.264/MSE as the only viewer transport; encoder, capture, decoder, and backpressure failures fail closed without format switching.
- Added a native Linux uinput Xbox 360-compatible virtual gamepad when `/dev/uinput` is available, with browser Gamepad API fallback otherwise.
- Reduced touch-stick radial deadzone and added pressure-aware analog trigger values.

## [v2027.1.11] — 2026-12-31

- Updated the notebook-agent runtime dependencies: FastAPI 0.170.7, Uvicorn 0.58.0, Playwright 1.66.1, NumPy 2.6.0, and Pillow 13.0.0.
- Updated relay dependencies: FastAPI 0.170.7, Uvicorn 0.58.0, and websockets 17.4; retained aiortc 1.18.0 because it is already current.
- Updated the relay container to the Python 3.15.3 slim Bookworm image.
- Added a dedicated test requirements file and updated HTTPX to 0.29.0.
- Expanded validation to Python 3.12 and 3.15, use Node.js 24, and verify the notebook-agent dependency set.
- Restored the Dependabot `dependencies` and `github_actions` labels after confirming both repository labels exist; the configuration matches the repository label set.
- Pinned all external GitHub Actions to verified full commit SHAs, retaining version comments so Dependabot can maintain the pins.
- Locked release publishing to a manifest-recorded commit SHA, added immutable-tag mismatch checks, source metadata, signed attestations, and automatic GHCR workflow dispatch.
- Added regression tests for release-manifest parsing, action pinning, legacy login rate limiting, and legacy control-input validation.
- Hardened the legacy authentication and control services with bounded login failures, strict message validation, command throttling, bounded subprocess concurrency, and timeout cleanup.
- Kept legacy standalone components explicitly separate from the current Render relay deployment.
- Documented the GHCR package-level GitHub Actions Write permission needed by the repository's `GITHUB_TOKEN`.

See [release notes](docs/releases/v2027.1.11.md) for verification scope and known limitations.

## [v2027.1.10] — 2026-12-30

- Hardened the Render relay and notebook-agent connection lifecycle.
- Added phone PIN pairing and browser Gamepad API emulation.
- Added sampled phone-to-agent acknowledgement timing.
- Reduced H.264 fragment/VBV buffering and bounded relay MSE buffering.
- Added TV Auto playback adaptation between 720p60 and 720p30.
- Added release checks for Python, browser JavaScript, relay integration and Docker image builds.

See [release notes](docs/releases/v2027.1.10.md) for verification scope and known limitations.
