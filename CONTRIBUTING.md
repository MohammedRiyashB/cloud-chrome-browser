<div align="center">

<img src="https://images.unsplash.com/photo-1728453788250-d5cc06ac5cae?auto=format&fit=crop&w=1400&q=82" alt="Illustrative game controller in front of a television; not a Cloud Chrome screenshot" width="88%">

<sub>Illustrative project-context photography, not a screenshot of Cloud Chrome. Photo: <a href="https://unsplash.com/photos/a-video-game-controller-sitting-in-front-of-a-tv-C6oEx8wBTw8">Jakub Żerdzicki</a> · <a href="https://unsplash.com/license">Unsplash License</a>.</sub>

# 🤝 Contributing to Cloud Chrome

**Help improve the browser, relay, streaming pipeline, controller, and developer experience.**

<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser"><img src="https://img.shields.io/badge/Repository-Cloud_Chrome-24292f?style=for-the-badge&logo=github&logoColor=white" alt="Repository"></a>
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/issues"><img src="https://img.shields.io/badge/Issues-Bugs_%26_ideas-8957e5?style=for-the-badge&logo=github" alt="Issues"></a>
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/actions"><img src="https://img.shields.io/badge/CI-GitHub_Actions-2088ff?style=for-the-badge&logo=githubactions&logoColor=white" alt="GitHub Actions"></a>

</div>

---

## ✨ Ways to contribute

| Area | Helpful contributions |
|---|---|
| 🐛 Bug reports | Reproducible failures, device/browser details, redacted logs, and clear expected-versus-actual behaviour. |
| 🧩 Code | Relay reliability, browser lifecycle, streaming, input handling, controller UX, and accessibility improvements. |
| 🎨 Interface | TV readability, remote navigation, phone layout, responsive behaviour, and clear playback states. |
| 🧪 Testing | Regression tests, protocol contract checks, browser compatibility reports, and deployment validation. |
| 📚 Documentation | Setup corrections, troubleshooting, diagrams, security guidance, and clearer limitations. |
| ⚙️ Operations | CI improvements, container build reliability, dependency updates, and deployment diagnostics. |

## 🧭 Project architecture

```mermaid
flowchart TD
  TV["TV viewer<br/>Firebase Hosting"] --> CFG["backend-config.js"]
  PHONE["Phone controller<br/>Firebase Hosting"] --> CFG
  CFG -->|"WSS"| EDGE["Cloudflare Quick Tunnel"]
  EDGE --> RELAY["Colab FastAPI relay<br/>relay_server.py"]
  subgraph AGENT["Google Colab T4 runtime"]
    KA["kaggle_agent.py"]
    CHROME["server.py<br/>Playwright + Chromium"]
    STREAM["nvenc_stream.py<br/>x11grab / NVENC H.264"]
  end
  RELAY <-->|"Authenticated local channel"| KA
  KA <--> CHROME
  CHROME --> STREAM
  STREAM --> KA
```

| Path | Responsibility |
|---|---|
| `relay_server.py` | FastAPI/WebSocket relay, authentication, phone pairing, and stream forwarding. |
| `login.html` | TV login, playback, quality selection, and TV input handling. |
| `controller.html` | Phone pairing and touch-gamepad interface. |
| `kaggle_agent.py` | Authenticated notebook agent, streaming loop, and reconnect logic. |
| `server.py` | Playwright Chromium lifecycle, Xvfb display capture setup, and native/browser gamepad routing. |
| `nvenc_stream.py` | FFmpeg H.264 NVENC capability probe and streaming path. |
| `scripts/release_target.py` | Strict parser for release target commit manifests. |
| `tests/` | Relay, release-manifest, Firebase frontend, legacy-hardening, and JavaScript syntax checks. |
| `firebase/public/` | Generated Firebase Hosting copies of the TV, phone, and gamepad test pages. |
| `scripts/build_firebase_frontend.py` | Rebuilds the Firebase pages from canonical root HTML sources. |
| `.github/workflows/` | Static checks, relay integration, secret scanning, source release, and GHCR publishing. |

The repository also retains a separate legacy group: `auth_server.py`, `control_server.py`, `viewer.html`, `start.sh`, and `nginx.conf.template`. These are not deployed by the current Dockerfile. In particular, `viewer.html` expects the obsolete `/stream` endpoint; the active relay uses `/ws`. Do not treat the legacy group as a supported deployment without dedicated end-to-end tests.

## 🧰 Development setup

### Prerequisites

- Git and Python 3.12 or 3.15; CI validates both versions.
- Node.js 24 for the inline JavaScript syntax checks.
- FFmpeg, Xvfb, PulseAudio, and xdotool when running the notebook browser agent locally.
- Docker only when building or testing the relay container.

### Clone and install

```bash
git clone https://github.com/MohammedRiyashB/cloud-chrome-browser.git
cd cloud-chrome-browser
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install chromium --with-deps
```

For a notebook-style browser runtime on Ubuntu, install the system tools separately:

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg xvfb pulseaudio xdotool
```

The active deployment publishes the static TV, phone, and gamepad clients from `firebase/public` to Firebase Hosting. The existing Colab runtime launches the FastAPI relay and GPU browser agent together. The root Dockerfile is retained as a legacy packaging/test artifact and is not part of the Firebase + Colab deployment path.

## 🧪 Run checks before opening a pull request

Run the Python contract and relay integration tests:

```bash
python -m unittest discover -s tests -v
```

Run the same core compile and frontend syntax checks used by the repository's current CI workflow:

```bash
python -m compileall -q server.py relay_server.py kaggle_agent.py nvenc_stream.py
python scripts/build_firebase_frontend.py --check
python -m unittest discover -s tests -v
python tests/check_frontend_js.py
```

Build the relay container when your change affects relay packaging or runtime dependencies:

```bash
docker build -t cloud-chrome-relay:dev .
```

> **CI workflow map:**
 >
 > - `.github/workflows/ci.yml` compiles the core modules on Python 3.12 and 3.15, validates embedded TV/controller JavaScript with Node.js 24, and installs/checks the pinned notebook-agent dependency set.
 > - `.github/workflows/connection-check.yml` is a separate test job: it installs relay/test dependencies, runs `pip check`, compiles the repository, runs the Python unit and integration suite on Python 3.12 and 3.15, validates frontend JavaScript, and builds the production Docker image on Python 3.15.
 > - `.github/workflows/secret-scan.yml` checks repository history and incoming changes with Gitleaks.
 >
 > A green `ci.yml` run alone is not evidence that the relay integration suite or Docker image build ran; check the separate Connection integrity workflow too.

## 🔁 Recommended contribution workflow

```mermaid
flowchart TD
  A["Choose an issue or describe a focused change"] --> B["Create a feature branch"]
  B --> C["Make the smallest safe change"]
  C --> D["Add or update tests and docs"]
  D --> E["Run local checks"]
  E --> F["Open a pull request"]
  F --> G["CI and maintainer review"]
  G --> H["Changes requested or merged"]
```

1. Search existing issues and pull requests before starting duplicate work.
2. For a significant change, open an issue first to discuss the approach and compatibility impact.
3. Create a focused branch, for example `fix/relay-reconnect` or `docs/tv-setup`.
4. Keep changes narrow. Avoid mixing unrelated refactors, formatting sweeps, and feature work.
5. Add regression coverage for changed behaviour and update the relevant documentation.
6. Run the checks above and include the results in your pull request.
7. Open a pull request against `main`, explain the motivation, implementation, testing, and any limitations.

## 📋 Pull request checklist

- [ ] The change solves one clearly described problem or adds one focused capability.
- [ ] Python and JavaScript checks pass locally.
- [ ] Relevant unit/integration tests are added or updated and pass.
- [ ] TV and phone UI changes remain usable with the intended remote, keyboard, mouse, and touch inputs.
- [ ] Stream, relay, and controller protocol changes are documented.
- [ ] No secrets, access tokens, passwords, pairing PINs, cookies, or private logs are included.
- [ ] Documentation, configuration examples, and release notes are updated where needed.
- [ ] Claims about FPS, latency, controller support, DRM, and device compatibility are measured or clearly qualified.

## 🔐 Security-sensitive contributions

Do not open a public issue or pull request containing an unpatched vulnerability or exploit details. Follow the [Security Policy](SECURITY.md) and use a private disclosure route.

Never commit real values for `BROWSER_PASSWORD`, `RELAY_SECRET`, notebook credentials, GitHub tokens, or deployment secrets. Use dummy values in tests and examples.

Changes to authentication, WebSocket routing, PIN validation, session ownership, agent lifecycle, or secret handling should include focused security and regression tests.

## 🎮 Compatibility and testing expectations

Cloud Chrome prefers a Linux uinput Xbox 360-compatible virtual device when `/dev/uinput` is available; the browser Gamepad API is a compatibility fallback only. The native device is exposed through the Linux input subsystem, not Bluetooth or USB hardware. GeForce NOW controller recognition, TV-specific playback, DRM, and hardware compatibility must still be tested on the target device before being described as verified.

The project currently targets an experimental single active TV viewer and one authenticated notebook agent. Do not describe it as a multi-tenant production service or promise continuous availability or zero latency.

## 💬 Communication

- [Open a bug report or feature request](https://github.com/MohammedRiyashB/cloud-chrome-browser/issues).
- [Review current pull requests](https://github.com/MohammedRiyashB/cloud-chrome-browser/pulls).
- [Read the Security Policy](SECURITY.md) before reporting a potential vulnerability.
- [Browse project acknowledgements](CONTRIBUTORS.md) for AI assistants, services, tools, and technologies referenced by this project.

## 🙌 Recognition

Contributions are credited according to actual work performed. Tools, AI assistants, cloud providers, and libraries are acknowledged separately from human code contributors. See [`CONTRIBUTORS.md`](CONTRIBUTORS.md) for the acknowledgements list.

<div align="center">

**Thank you for helping make Cloud Chrome more reliable, accessible, and understandable.**

</div>