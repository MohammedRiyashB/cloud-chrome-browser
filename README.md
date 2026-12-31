<div align="center">

<p>
  <img src="https://images.unsplash.com/photo-1757774636742-0a5dc7e5c07a?auto=format&fit=crop&w=1400&q=82" alt="Illustrative gaming display on a television; not a Cloud Chrome screenshot" width="49%">
  <img src="https://images.unsplash.com/photo-1728453788250-d5cc06ac5cae?auto=format&fit=crop&w=1400&q=82" alt="Illustrative game controller in front of a television; not a Cloud Chrome screenshot" width="49%">
</p>

# CLOUD CHROME

### A cloud-powered Chromium experience for the big screen.

Run Chromium in a Colab or Kaggle notebook, relay it through a lightweight Render service, and control the remote browser from a TV or paired phone.

<p>
  <a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/releases/tag/v2027.1.11"><img src="https://img.shields.io/github/v/release/MohammedRiyashB/cloud-chrome-browser?display_name=tag&style=for-the-badge&color=76b900" alt="Latest release"></a>
  <a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/MohammedRiyashB/cloud-chrome-browser/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI status"></a>
  <a href="https://github.com/users/MohammedRiyashB/packages/container/cloud-chrome-browser"><img src="https://img.shields.io/badge/GHCR-v2027.1.11-2496ed?style=for-the-badge&logo=docker&logoColor=white" alt="GitHub Container Registry package"></a>
  <img src="https://img.shields.io/badge/Python-3.12%20%7C%203.15-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12 and 3.15 validation">
  <img src="https://img.shields.io/badge/Platform-linux%2Famd64-24292f?style=for-the-badge&logo=linux&logoColor=white" alt="Linux AMD64">
</p>

<p>
  <a href="https://cloud-chrome-browser.onrender.com/"><strong>↗ Open TV browser</strong></a>
  &nbsp;·&nbsp;
  <a href="https://cloud-chrome-browser.onrender.com/controller"><strong>🎮 Open phone controller</strong></a>
  &nbsp;·&nbsp;
  <a href="https://cloud-chrome-browser.onrender.com/gamepad-test"><strong>🕹️ Virtual Gamepad Lab</strong></a>
  &nbsp;·&nbsp;
  <a href="https://cloud-chrome-browser.onrender.com/healthz"><strong>Health check</strong></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/releases/tag/v2027.1.11"><strong>Release notes</strong></a>
</p>

<sub>These are illustrative context photos, not screenshots of the Cloud Chrome interface. Photos: <a href="https://unsplash.com/photos/television-screen-displaying-a-first-person-shooter-video-game-gHNUvoFxLwU">Andrey Matveev</a> · <a href="https://unsplash.com/photos/a-video-game-controller-sitting-in-front-of-a-tv-C6oEx8wBTw8">Jakub Żerdzicki</a> · <a href="https://unsplash.com/license">Unsplash License</a>.</sub>

</div>

---

## Windows 11 Cloud PC rebuild (experimental)

The repository now has an isolated `cloudpc/` architecture track for a Windows 11 VM hosted by a notebook worker. It separates the TV desktop/mouse client, phone keyboard client, VM host diagnostics and Render control plane. This is a staged foundation, not a claim that Windows boots on every Colab runtime: KVM, QEMU, OVMF, TPM support and sufficient persistent storage must be verified first. See [`cloudpc/README.md`](cloudpc/README.md) and [`cloudpc/ARCHITECTURE.md`](cloudpc/ARCHITECTURE.md).

## ✦ At a glance

Cloud Chrome separates the browser, the relay, and the screen:

- **Notebook runtime** — launches Playwright Chromium in a virtual display; GeForce NOW is the default start page.
- **Render relay** — serves the TV interface, authenticates the browser session, pairs the phone, and forwards video and input over WebSockets.
- **TV browser** — displays the remote browser session in a full-screen interface and forwards a gamepad connected to the TV (17 buttons / four axes).
- **Phone controller** — touch-only virtual Xbox-style gamepad. Render is used only for PIN authentication and WebRTC SDP signalling; controller packets travel directly from the phone to Colab over two WebRTC DataChannels. No physical gamepad, native uinput, TURN relay, or WebSocket input fallback is used.

> [!IMPORTANT]
> Cloud Chrome is an experimental remote-browser and streaming project. It is **not** an official NVIDIA GeForce NOW client, a native Xbox controller, or a certified Samsung TV application. Actual TV playback, DRM compatibility, and GeForce NOW controller recognition must be tested on the target device.

## ✨ Experience

<table>
  <tr>
    <td width="50%" valign="top">

### 🖥️ TV-first browser

- Chromeless Chromium app window.
- Full-screen TV viewer.
- On-screen keyboard and text input.
- Pointer, click, wheel, touch, and keyboard forwarding.
- Sound control when audio capture is available.

    </td>
    <td width="50%" valign="top">

### 🎮 Phone gamepad

- Six-digit TV pairing PIN.
- Two analog sticks.
- ABXY-style face buttons and shoulder controls.
- Swipeable D-pad.
- Landscape-oriented touch layout.
- Reconnect handling and input-state reset.

    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">

### 🎞️ Adaptive stream

- Direct X11/Xvfb display capture encoded as fragmented MP4 H.264 with NVIDIA NVENC.
- H.264/MSE is the only viewer transport; startup and playback failures stop/reconnect instead of changing to another image format.
- AAC stereo audio at 48 kHz / 192 kbps in the supported MSE path; PulseAudio startup verifies both the virtual output sink and its monitor capture source.
- Bounded relay queues for slow viewers.
- Auto profile switches between 720p60 and 720p30.

    </td>
    <td width="50%" valign="top">

### 🔐 Protected session

- TV access password.
- Shared secret for agent authentication.
- Six-digit phone pairing code.
- Login and PIN-attempt rate limiting.
- Reconnect and stale-agent handling.

    </td>
  </tr>
</table>

## 🧭 How the system works

```mermaid
flowchart LR
    subgraph LIVING["LIVING ROOM"]
        TV["📺 TV browser<br/>login.html"]
        PHONE["📱 Phone<br/>controller.html"]
    end

    subgraph RELAY["RENDER · RELAY"]
        GATE["🔐 FastAPI relay<br/>password · PIN · WebSockets"]
    end

    subgraph NOTEBOOK["COLAB / KAGGLE · NOTEBOOK RUNTIME"]
        AGENT["🔗 kaggle_agent.py<br/>authenticated agent"]
        CHROME["🌐 Playwright Chromium<br/>persistent app window"]
        GFN["☁️ GeForce NOW page<br/>default destination"]
        CAPTURE["🪟 Xvfb display<br/>FFmpeg x11grab"]
        ENCODE["🎥 FFmpeg<br/>NVIDIA NVENC H.264"]
        PAD["🎮 Chromium Gamepad API shim<br/>17 buttons · 4 axes"]
    end

    TV <-->|HTTPS + WSS video| GATE
    PHONE <-->|PIN pairing + input WSS| GATE
    GATE <-->|authenticated agent WSS| AGENT
    AGENT --> CHROME
    CHROME --> GFN
    GFN --> CAPTURE
    CAPTURE --> ENCODE
    ENCODE --> AGENT
    AGENT --> GATE
    AGENT --> PAD
    PAD --> CHROME
```

### Connection paths

| Component | Route | Purpose |
|---|---|---|
| TV interface | `/` | Password-protected viewer and stream controls |
| TV WebSocket | `/ws` | Video stream, browser input, status and quality messages |
| Phone interface | `/controller` | Touch gamepad and PIN entry |
| Virtual gamepad lab | `/gamepad-test` | Dual touchscreen gamepad tests: Cloud Chrome standard mapping and GFN native-layout reference mapping |
| Phone WebSocket | `/controller/ws` | PIN pairing, keepalive and WebRTC SDP signalling only; no controller payloads |
| Gamepad log WebSocket | `/gamepad-test/ws` | Bounded, sanitized input diagnostics written to Render runtime logs |\n| Notebook agent | `/agent` | Authenticated browser-agent connection |
| Health endpoint | `/healthz` | Relay and agent connection status |

### Video pipeline

1. The agent starts Xvfb and launches Chromium in a chromeless, full-screen app window.
2. FFmpeg captures that display directly with `x11grab`; there is no CDP image-frame capture stage.
3. FFmpeg encodes the captured frames with NVIDIA `h264_nvenc` into fragmented MP4/H.264.
4. The Render relay forwards H.264 data to the TV; the TV consumes it through Media Source Extensions (MSE).
5. If Xvfb, `x11grab`, NVENC, or TV MSE support is unavailable, the H.264 stream fails closed and reports an error. It never switches to an image transport.

`CAPTURE_MODE=x11grab` is mandatory. The agent overrides older notebook cells that set `BROWSER_HEADLESS=1`, because this capture method requires Xvfb.

## 🎚️ Stream profiles

| Profile | Resolution target | Capture target | Intended use |
|---|---:|---:|---|
| **Auto · Network adaptive** | 1920 × 1080 first | 60 FPS, falls back to 720p60/30 | Recommended quality-first profile |
| `720p60` | 1280 × 720 | 60 FPS | Balanced manual profile |
| `720p30` | 1280 × 720 | 30 FPS | Compatibility and weaker links |
| `1080p30` | 1920 × 1080 | 30 FPS | Higher detail, lower frame target |
| `1080p60` | 1920 × 1080 | 60 FPS | High-load manual profile |
| `720p120` / `1080p120` | 720p / 1080p | 120 FPS | Experimental capture targets |
| `1440p60` / `4k30` | 1440p / 4K | 60 / 30 FPS | Very high-load targets |

**What Auto actually does:** it starts at 1080p60 and steps down to 720p60 or 720p30 when MSE playback-buffer and relay-backpressure signals show that the TV is falling behind. It can recover to 1080p60 after sustained healthy playback. This is playback adaptation—not a direct measurement of raw hotspot or internet bandwidth. The adaptation changes the H.264 capture profile only; the transport remains H.264/MSE.

The listed FPS values are capture targets, not guaranteed display or game frame rates. Resolution and FPS depend on the notebook runtime, encoder, network, TV browser, and GeForce NOW session.

## 🎮 Controller: what it is—and what it is not

The phone is the only supported controller input source in this configuration. It uses the on-screen touch gamepad and sends input directly to Colab through two WebRTC DataChannels:

- `cc-analog-v2`: unordered, zero-retransmit binary snapshots for four stick axes and two pressure-sensitive triggers. The phone samples at a best-effort 120 Hz and the receiver keeps only the newest state.
- `cc-buttons-v2`: ordered, reliable binary press/release events for the 15 digital buttons. A state snapshot is sent when the channels open or recover.
- Binary v2 packets carry sequence numbers and monotonic timestamps. The analog channel returns compact acknowledgements for phone-to-agent RTT diagnostics.
- Render handles the six-digit PIN and SDP signalling only. It never forwards phone gamepad payloads.
- ICE uses STUN only. TURN is disabled, and there is no WebSocket gamepad fallback. Direct P2P may fail on restrictive carrier/mobile networks; in that case the controller reports the failure instead of silently routing input through Render.
- Colab exposes the phone's virtual controller through the browser Gamepad API shim in the top-level page and embedded frames. Native Linux `uinput` and the `evdev` dependency are deliberately removed. GeForce NOW/game recognition still needs to be verified in a live session.

The input acknowledgement shown on the phone measures a sampled phone-to-agent acknowledgement path. It does **not** measure the time until a game reacts or the resulting video frame reaches the TV. A true 0 ms internet round trip is not possible.

### Dual Virtual Gamepad Lab

Open the [Virtual Gamepad Test Lab](https://cloud-chrome-browser.onrender.com/gamepad-test) on a phone and tap the central gamepad icon to choose a mode:

- **Our Virtual Gamepad** — Cloud Chrome's Standard Gamepad 17-button / four-axis mapping.
- **GeForce NOW Virtual Gamepad** — a reference simulation of the Android key codes and stick settings observed in the uploaded GeForce NOW 6.41.39474672 APK.
- **Dual Test** — one touchscreen interaction updates both mapping states and creates separate Our / GFN event logs.

The GFN reference includes the overlay BACK, MENU and START key codes, ABXY, shoulder/trigger buttons, D-pad, both sticks, Android action values, raw key codes and NVIDIA stick deadzone/scale. The GFN event format is a simulation based on static APK inspection; it is not the proprietary NVIDIA runtime or JNI implementation.

When connected to a TV PIN, the selected virtual pad is normalized to the Cloud Chrome 17-button/four-axis contract before it is sent through the existing relay. The separate diagnostics WebSocket writes sanitized lines with the `[gamepad-lab]` prefix to Render runtime logs. These are service logs, not permanent database records.

The source-based mapping report is in [docs/GFN_GAMEPAD_AUDIT.md](docs/GFN_GAMEPAD_AUDIT.md).

## 🚀 Getting started

Cloud Chrome has two independently running parts: the Render relay and the notebook browser agent. Both must be online for a TV session.

### 1. Deploy the Render relay

The repository's `Dockerfile` builds the lightweight relay image. It does not install Chromium, Playwright, CUDA, or the notebook encoder dependencies.

Create or use a Render **Web Service** connected to this repository:

| Setting | Value |
|---|---|
| Repository | `MohammedRiyashB/cloud-chrome-browser` |
| Branch | `main` |
| Runtime | Docker |
| Dockerfile | `./Dockerfile` |
| Health-check path | `/healthz` |

Set these environment variables in Render:

| Variable | Required | Description |
|---|---:|---|
| `BROWSER_PASSWORD` | Yes | Password entered on the TV viewer |
| `RELAY_SECRET` | Yes | Shared secret used by the notebook agent |
| `PORT` | Render-managed | Render supplies the service port |

Generate strong, separate secret values. Do not commit them to the repository, paste them into screenshots, or print them in notebook logs.

The existing project endpoint is:

- TV viewer: `https://cloud-chrome-browser.onrender.com/`
- Health: `https://cloud-chrome-browser.onrender.com/healthz`
- Phone controller: `https://cloud-chrome-browser.onrender.com/controller`

Render references: [Docker on Render](https://render.com/docs/docker) · [Deploy a prebuilt image](https://render.com/docs/deploying-an-image).

### 2. Prepare and auto-start the notebook agent

Use a fresh Google Colab or Kaggle notebook and select a GPU runtime (NVIDIA T4 when available). Run this **single cell**. It pulls the latest `main` branch, installs the notebook dependencies (including PulseAudio and the required aiortc direct WebRTC P2P input transport), installs Chromium, and starts the agent:

```python
from pathlib import Path
from getpass import getpass
from IPython.display import display, IFrame
import os
import subprocess
import sys

repo = Path("/content/cloud-chrome-browser")
repo_url = "https://github.com/MohammedRiyashB/cloud-chrome-browser.git"

if (repo / ".git").is_dir():
    subprocess.run(
        ["git", "-C", str(repo), "pull", "--ff-only", "origin", "main"],
        check=True,
    )
else:
    subprocess.run(
        ["git", "clone", "--branch", "main", "--depth", "1", repo_url, str(repo)],
        check=True,
    )

os.environ["RENDER_URL"] = "https://cloud-chrome-browser.onrender.com"
os.environ["RELAY_SECRET"] = getpass("Render RELAY_SECRET: ")
os.environ["ENABLE_AUDIO"] = "1"
os.environ["CAPTURE_MODE"] = "x11grab"

# Render the existing controller UI directly inside this Colab cell output.
display(IFrame(
    src="https://cloud-chrome-browser.onrender.com/controller",
    width="100%",
    height=720
))

os.chdir(repo)
subprocess.run([sys.executable, "-u", "colab_bootstrap.py"], check=True)
```

The bootstrap installs `ffmpeg`, `Xvfb`, `pulseaudio`, `pulseaudio-utils`, `xdotool`, the Python requirements, `aiortc`, and Playwright Chromium. It then launches `kaggle_agent.py`.

**Automatic startup sequence:** after authenticating to Render, the agent verifies NVIDIA NVENC, starts PulseAudio and its capture monitor, launches the Chromium/Xvfb browser, selects the available gamepad backend, and only then reports `agent-ready`. The browser is prepared before the TV viewer starts streaming, so the first TV connection no longer has to wait for Colab to initialize Chromium/audio. The agent continues retrying transient Render/WebSocket disconnects.

Check the live Render relay status at [Health](https://cloud-chrome-browser.onrender.com/healthz). Wait for:

- `agent_connected: true`
- `agent_ready: true`
- `browser_started: true`
- `nvenc_ready: true`
- `audio_ready: true` (audio capture is ready)
- `gamepad_backend: "browser-gamepad"`

If `audio_ready` is false, inspect the Colab output for the `[audio]` error; the viewer will correctly show Audio unavailable until PulseAudio capture is ready. The TV browser may still require one tap on **Tap for sound** to permit audio playback.

Keep the Colab cell running. Colab does not keep a GPU runtime alive after its session is stopped or disconnected; the cell must be run again when Colab recycles the runtime.

### 3. Connect the TV

1. Open the [Cloud Chrome TV viewer](https://cloud-chrome-browser.onrender.com/).
2. Enter the `BROWSER_PASSWORD` configured in Render.
3. Choose **Auto · Network adaptive** to start with the recommended profile.
4. Connect and wait for the browser stream to start.
5. Use the TV remote, compatible mouse, keyboard, and on-screen controls.

### 4. Pair the phone

1. Open [the phone controller](https://cloud-chrome-browser.onrender.com/controller) on your phone.
2. Read the six-digit pairing PIN displayed by the TV.
3. Enter the PIN and connect.
4. Hold the phone in landscape orientation and use the sticks, face buttons, shoulders and D-pad.

The pairing PIN is tied to the active TV session. Ending the TV session invalidates that pairing.

## 📦 Published container image

The relay container is also published to GitHub Container Registry:

**Image:** `ghcr.io/mohammedriyashb/cloud-chrome-browser`

| Tag | Meaning |
|---|---|
| `v2027.1.11` | Version-pinned release image |
| `latest` | Most recently published image |
| `sha-<commit>` | Immutable source-commit tag generated for each release |

The release-specific image digest and its provenance are published with the GHCR image.

**Platform:** `linux/amd64`

Pull the versioned image:

```bash
docker pull ghcr.io/mohammedriyashb/cloud-chrome-browser:v2027.1.11
```

If the package is still private, authenticate first with a GitHub token that has `read:packages` access:

```bash
echo "$GHCR_TOKEN" | docker login ghcr.io -u "$GITHUB_USERNAME" --password-stdin
```

Then run the relay locally:

```bash
docker run --rm -p 10000:10000 \
  -e PORT=10000 \
  -e BROWSER_PASSWORD="replace-with-a-strong-password" \
  -e RELAY_SECRET="replace-with-a-separate-long-secret" \
  ghcr.io/mohammedriyashb/cloud-chrome-browser:v2027.1.11
```

> [!NOTE]
> This image contains the **Render relay and TV web interface only**. It is not the notebook browser agent and does not contain the T4/NVENC runtime. Start `kaggle_agent.py` separately in Colab or Kaggle. Package visibility can be managed under [GitHub Packages settings](https://github.com/users/MohammedRiyashB/packages/container/cloud-chrome-browser) using [GitHub's access and visibility guide](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility).
>
> **GHCR publishing permission:** the existing package must grant this repository's GitHub Actions access with the **Write** role. Open the package settings, find **Manage Actions access**, add `MohammedRiyashB/cloud-chrome-browser`, and select **Write**. This is separate from choosing whether the package is Public or Private. After changing access, rerun [Publish Docker image to GHCR](https://github.com/MohammedRiyashB/cloud-chrome-browser/actions/workflows/publish-ghcr.yml) and select the release tag. The workflow uses the repository's `GITHUB_TOKEN`; do not commit a personal access token.

## 🛠️ Configuration reference

| Variable | Used by | Purpose |
|---|---|---|
| `BROWSER_PASSWORD` | Render relay | Protects TV viewer access |
| `RELAY_SECRET` | Render + notebook | Authenticates the agent connection |
| `RENDER_URL` | Notebook agent | Base URL of the Render relay |
| `CAPTURE_MODE` | Notebook browser | Must be `x11grab`; direct Xvfb display capture is the only stream capture path |
| `NVIDIA_EGL_LIBRARY` | Notebook browser | Optional explicit NVIDIA EGL driver-library path; the agent also searches standard paths including `/usr/lib64-nvidia` |
| `NVIDIA_EGL_VENDOR_FILE` | Notebook browser | Optional explicit GLVND NVIDIA EGL vendor JSON path; a temporary manifest is generated automatically when the driver library is found |
| `ENABLE_AUDIO` | Notebook browser | Enables optional PulseAudio capture when available |
| `BROWSER_WIDTH` / `BROWSER_HEIGHT` | Notebook browser | Capture viewport dimensions |
| `STREAM_FPS` | Notebook browser | Capture target used by configured profiles |

In NVIDIA-only mode, the agent searches the NVIDIA driver libraries (including Colab's `/usr/lib64-nvidia`), creates a private GLVND manifest when needed, and runs a real EGL surfaceless OpenGL context probe before Chromium starts. The probe must report an NVIDIA EGL vendor and NVIDIA OpenGL vendor/renderer. The child Chromium environment then selects the verified NVIDIA EGL platform, enables GPU rendering, and disables software rasterization and Vulkan fallback. Chromium's own WebGL renderer is checked again after launch; if it is missing, SwiftShader, or anything other than NVIDIA, browser startup fails closed. There is no software-renderer override. The separate FFmpeg probe must also complete a real `h264_nvenc` encode before browser startup, so both Chromium rendering and stream encoding are independently verified on the NVIDIA GPU. A missing `/dev/dri/renderD128` is not by itself a failure when the NVIDIA EGL surfaceless context works.

## 🔍 Health checks and troubleshooting

| Symptom | Check |
|---|---|
| TV says the agent is offline | Start the notebook cell and confirm the agent authentication message. |
| Agent authentication fails | Verify `RENDER_URL` and that Render and the notebook use the exact same `RELAY_SECRET`. |
| TV password is rejected | Check `BROWSER_PASSWORD` in Render; it is separate from `RELAY_SECRET`. |
| Black screen or MSE playback error | Try `720p30`; verify Xvfb and FFmpeg `x11grab` start, NVENC is available, and the TV browser supports H.264 Media Source Extensions. The stream intentionally stops instead of changing formats. |
| No NVENC encoder | Check the notebook GPU and FFmpeg build. `h264_nvenc` must pass the encode probe; without it the H.264-only stream cannot start. |
| Phone PIN rejected | Reconnect the TV to generate a fresh PIN; make sure the TV session is still active. |
| Phone disconnects | Reconnect and check the notebook/relay connection. Controller state resets on disconnect. |
| Controller connects but the game does not respond | Check that `/healthz` reports `gamepad_backend: "browser-gamepad"` and that the notebook reports the Cloud Chrome Gamepad API shim active in the GeForce NOW frame(s). |
| Video feels delayed | Try 720p30, use a stable 5 GHz Wi-Fi or Ethernet link where possible, and check notebook/Render logs. No setting can remove internet latency. |

The relay health endpoint is:

```text
https://cloud-chrome-browser.onrender.com/healthz
```

It reports relay configuration and connection-state indicators; it does not certify successful GeForce NOW gameplay or controller recognition.

## 🔐 Security and operational notes

- Use strong, separate values for `BROWSER_PASSWORD` and `RELAY_SECRET`.
- Keep secrets in Render environment variables and the notebook's secret/input facility—not in Git.
- Do not share the active TV pairing PIN publicly.
- Stop old notebook agents before starting a replacement session.
- A notebook session can disconnect or lose its GPU allocation; the Render relay cannot keep the browser alive after its agent stops.
- The current Render service uses a Free plan. Continuous availability, cold-start behavior and latency are not guaranteed.
- The relay is designed for a single active TV viewer and an authenticated notebook agent, not a multi-tenant production streaming fleet.

## ✅ Release and verification

**Current release:** [`v2027.1.11`](https://github.com/MohammedRiyashB/cloud-chrome-browser/releases/tag/v2027.1.11) · **Release date:** 31 December 2026.

The release notes record successful automated validation of:

- Python contract, relay-integration, release-manifest and legacy-hardening tests.
- Python compilation.
- JavaScript syntax checks for the TV page, phone controller and injected Gamepad API.
- Production relay Docker image build.
- Render deployment reported as live at release time.

The GitHub Actions workflow validates repository changes. CI cannot prove that a particular Samsung TV can play the stream, that a particular GeForce NOW session accepts the emulated gamepad, or that a physical input device works end-to-end.

New release publishing dispatches the matching GHCR image workflow after source archives, SBOM, checksums, and attestations are uploaded. Existing release tags remain immutable; manual GHCR publishing remains available from the workflow's `workflow_dispatch` input.

Useful links: [CI workflow](https://github.com/MohammedRiyashB/cloud-chrome-browser/actions/workflows/ci.yml) · [GHCR publishing workflow](https://github.com/MohammedRiyashB/cloud-chrome-browser/actions/workflows/publish-ghcr.yml) · [Changelog](CHANGELOG.md) · [Full release notes](docs/releases/v2027.1.11.md).

## 🗂️ Project map

| Path | Responsibility |
|---|---|
| `relay_server.py` | Render FastAPI/WebSocket relay, authentication, phone pairing and stream forwarding |
| `login.html` | TV viewer, login, playback, quality selection and TV input handling |
| `controller.html` | Phone pairing screen and touch gamepad |
| `gamepad-test.html` | Dual touchscreen virtual gamepad lab: Cloud Chrome standard pad, GFN native-layout reference simulator, separate logs and optional relay pairing |\n| `docs/GFN_GAMEPAD_AUDIT.md` | Static inspection findings for the uploaded GeForce NOW Android package and virtual-controller mapping |
| `kaggle_agent.py` | Notebook-side authenticated agent, streaming loop and reconnect logic |
| `server.py` | Notebook-side Playwright Chromium lifecycle, direct X11 capture setup, and gamepad routing |
| `nvenc_stream.py` | FFmpeg H.264 NVENC capability probe and optional encoding path |
| `Dockerfile` | Python 3.15.3 slim Render relay image |
| `requirements-relay.txt` | Dependencies installed in the Render relay container |
| `requirements.txt` | Notebook/browser runtime dependencies |
| `scripts/release_target.py` | Exact SHA parser used by release workflow validation |
| `tests/` | Relay, contract, release-manifest, legacy-hardening and frontend checks |
| `docs/releases/` | Versioned release notes |

### Retained legacy files (not in the current deployment)

`auth_server.py` and `control_server.py` are standalone legacy services; `viewer.html` expects the old `/stream` route rather than the current relay's `/ws` route; `start.sh` and `nginx.conf.template` belong to an older Nginx deployment. They are not copied into the production Docker image and are not supported as a combined deployment.

## 📚 Official references

- [Render: Docker deployments](https://render.com/docs/docker)
- [Render: Deploy a prebuilt image](https://render.com/docs/deploying-an-image)
- [GitHub Packages: access control and visibility](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility)
- [Google Colab: GPU runtime information](https://colab.research.google.com/notebooks/pro.ipynb)
- [Kaggle: notebook setup and accelerators](https://www.kaggle.com/docs/notebooks)
- [Playwright: browser installation](https://playwright.dev/python/docs/browsers)
- [NVIDIA: NVENC programming guide](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.1/nvenc-video-encoder-api-prog-guide/index.html)
- [NVIDIA: GeForce NOW system requirements](https://www.nvidia.com/en-us/geforce-now/system-reqs/)

---

<div align="center">

**Cloud Chrome · v2027.1.11**

Built for experimentation. Be honest about the limits. Test on the device that matters.

<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser">Repository</a>
&nbsp;·&nbsp;
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/releases">Releases</a>
&nbsp;·&nbsp;
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/issues">Issues</a>

</div>

---

## Project documentation

- [Architecture](ARCHITECTURE.md) — system components, routes, data flows, and deployment boundaries.
- [Threat model](THREAT_MODEL.md) — assets, trust boundaries, risks, and residual limitations.
- [Roadmap](ROADMAP.md) — completed foundation and future priorities.
- [Maintainers](MAINTAINERS.md) — current project responsibilities.
- [Security policy](SECURITY.md) — vulnerability reporting and secret-handling guidance.
- [Contributing](CONTRIBUTING.md) — contribution process and review expectations.
- [Releases](https://github.com/MohammedRiyashB/cloud-chrome-browser/releases) — versioned source archives, SBOMs, checksums, and attestations for releases produced by the updated workflow.

### Verify a release download

After downloading an archive and its accompanying `SHA256SUMS` file, run:

```bash
sha256sum --check SHA256SUMS
```

Verify the provenance of an archive with GitHub CLI:

```bash
gh attestation verify cloud-chrome-browser-vX.Y.Z-source.tar.gz --repo MohammedRiyashB/cloud-chrome-browser
```

Replace `vX.Y.Z` with the release tag. Checksums detect accidental or malicious file changes only when the checksum file itself is trusted; artifact attestations provide separate build-origin evidence.


## Controller V2 · direct phone-to-Colab input

- Touchscreen virtual controller only: no physical controller or Bluetooth gamepad is required.
- The phone sends 19-byte binary analog snapshots at a best-effort 120 Hz over `cc-analog-v2` (unordered, zero retransmits).
- Digital button edges use `cc-buttons-v2` (ordered and reliable). The receiver validates sequence numbers, coalesces pending state and injects the latest Standard Gamepad state through the Chromium Gamepad API bridge.
- The controller calibration panel stores a configurable touch-stick deadzone and response curve locally on the phone.
- The diagnostics HUD reports measured input sample rate, direct-channel acknowledgement RTT, skipped analog snapshots and the selected ICE candidate path.
- Render is signalling-only for the phone: PIN authentication, keepalive and SDP offer/answer. Gamepad payloads do not transit Render.
- STUN-only ICE is configured. TURN servers and WebSocket input fallback are disabled. Direct P2P is not possible on every mobile carrier/NAT; if ICE cannot establish a direct route, the controller reports an error and does not fall back to relayed input.
- The acknowledgement RTT is a sampled phone-to-Colab round trip. It is not game-response latency or input-to-TV latency. 0 ms end-to-end latency is not physically achievable.
