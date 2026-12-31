# Cloud Chrome Roadmap

This roadmap describes direction, not guaranteed delivery dates. Priorities may change as testing, reliability, security, and maintainer capacity become clearer.

## Project status

Cloud Chrome is an experimental remote Chromium prototype. It separates a notebook-hosted browser agent, a lightweight Render relay, a TV viewer, and a paired phone controller.

## Completed foundation

- [x] FastAPI/WebSocket relay with TV, controller, and authenticated agent paths.
- [x] Playwright Chromium agent for Colab/Kaggle notebook runtimes.
- [x] TV-oriented viewer with pointer, keyboard, touch, wheel, and remote-key forwarding.
- [x] Phone touchscreen virtual gamepad with direct WebRTC P2P binary input, Chromium Gamepad API shim, and STUN-only ICE; native uinput/TURN/WebSocket input fallback removed.
- [x] Direct Xvfb `x11grab` → NVIDIA NVENC → H.264/MSE-only transport; failures close/reconnect without image fallback.
- [x] Connection and frontend validation workflows.
- [x] Project governance documents, issue templates, CODEOWNERS, and Dependabot configuration.

## Current hardening work

- [x] Add a Gitleaks workflow for repository-history and incoming-change secret checks.
- [x] Generate SPDX JSON SBOMs for release source archives.
- [x] Publish SHA-256 checksums for release assets.
- [x] Create GitHub artifact attestations for release files and GHCR images.
- [x] Automate versioned source archive and SBOM release uploads.
- [x] Review the latest secret-scan, release, and image-attestation workflow definitions.
- [ ] Verify fresh successful secret-scan, release, and image-attestation runs after the hardened workflows land.
- [ ] Enable and verify GitHub-native secret scanning and push protection in repository security settings where available.
- [ ] Configure an appropriate main-branch ruleset after required checks have stable names and are verified.
- [x] Pin third-party GitHub Actions to verified full commit SHAs, with version comments for Dependabot updates.
- [x] Validate release source manifests against the exact target commit and refuse to move an existing tag.
- [x] Keep current relay architecture and retained legacy components explicitly separated in project documentation.
- [ ] Review the first full release + GHCR dispatch after this workflow hardening change lands.

The checked items describe files and workflow definitions committed to the repository; they do not mean the new workflows have already completed successfully.

## Next priorities

1. **Real-device validation** — test video, audio, keyboard, remote keys, pointer movement, and controller behavior on the intended Samsung TV and browser versions.
2. **Controller compatibility evidence** — verify direct STUN-only phone-to-Colab WebRTC on mobile carrier networks, confirm Chromium exposes the virtual Gamepad API shim in GeForce NOW, and benchmark input-to-screen delay. Do not describe a virtual uinput device as a physical Bluetooth/USB controller.
3. **Release confidence** — verify the first downloadable archives, SHA-256 checksums, SPDX SBOM, and provenance attestations from a fresh release.
4. **Operational reliability** — improve reconnect diagnostics, service health reporting, stale-agent handling, and bounded-buffer observability.
5. **Configuration safety** — document required environment variables, safe secret rotation, and supported deployment combinations.

## Longer-term exploration

- Explicit session lifecycle and clean shutdown/restart behavior.
- A designed multi-session architecture, with isolation and resource limits before any multi-user scaling claim.
- More systematic stream adaptation and measured end-to-end latency telemetry.
- Reproducible test coverage for TV-browser differences and failure recovery.
- A native controller path only if the hosting platform and browser security model support it reliably.

## Non-goals and constraints

- No promise of zero-millisecond internet latency.
- No claim of certified Samsung TV, DRM, or GeForce NOW compatibility.
- No claim that the phone controller is a native HID or XInput device.
- No promise of million-user or multi-tenant capacity from the current single-session prototype.
- No 24/7 uptime guarantee from a free-tier Render deployment or an on-demand notebook runtime.

## How to influence the roadmap

Open a feature request with the user problem, target device/runtime, expected behavior, and a way to verify the result. See [SUPPORT.md](SUPPORT.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
