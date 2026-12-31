<div align="center">

<img src="https://img.shields.io/badge/Cloud_Chrome-Support_Center-172554?style=for-the-badge&logo=github&logoColor=white" alt="Cloud Chrome support center">
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/issues"><img src="https://img.shields.io/badge/Help-GitHub_Issues-8957e5?style=flat-square&logo=github" alt="GitHub issues"></a>
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/actions"><img src="https://img.shields.io/badge/Build-GitHub_Actions-2088ff?style=flat-square&logo=githubactions&logoColor=white" alt="GitHub Actions"></a>

# 🛟 Cloud Chrome Support

**Find setup help, diagnose common problems, and report issues safely.**

</div>

---

## 🚦 Start here

| I need help with… | Best place to go |
|---|---|
| Installation, setup, or usage | Read the [README and setup guide](README.md). |
| A reproducible bug | [Open a GitHub issue](https://github.com/MohammedRiyashB/cloud-chrome-browser/issues) with the details below. |
| A new capability or improvement | Open an issue and describe the use case and expected behaviour. |
| A security vulnerability | Follow [SECURITY.md](SECURITY.md) and report it privately. Do not open a public issue. |
| Contributing code or documentation | Read [CONTRIBUTING.md](CONTRIBUTING.md). |
| Community behaviour concern | See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). |
| What tools and technologies are acknowledged | See [CONTRIBUTORS.md](CONTRIBUTORS.md). |
| A released version or its changes | Visit [GitHub Releases](https://github.com/MohammedRiyashB/cloud-chrome-browser/releases) and [CHANGELOG.md](CHANGELOG.md). |

## 🧭 Understand the two-part setup

Cloud Chrome needs both the hosted relay and the notebook browser agent to be running:

```mermaid
flowchart LR
  TV["📺 TV viewer"] <-->|"HTTPS / WSS"| R["☁️ Render relay"]
  PHONE["📱 Phone controller"] <-->|"Pairing / input"| R
  R <-->|"Authenticated agent channel"| A["🧪 Colab / Kaggle agent"]
  A --> C["🌐 Playwright Chromium"]
```

- **Relay:** hosts the TV interface, validates the TV password, pairs the phone, and forwards messages.
- **Notebook agent:** launches and controls Chromium, captures the browser, and sends the stream through the relay.
- **TV and phone:** connect to the relay; the phone pairs with the active TV session using the displayed six-digit PIN.

If the notebook session stops, the relay cannot keep the remote browser running by itself.

## 🔧 Quick troubleshooting

| Symptom | Checks to try |
|---|---|
| TV page does not load | Check the [live TV endpoint](https://cloud-chrome-browser.onrender.com/) and [relay health endpoint](https://cloud-chrome-browser.onrender.com/healthz). A free hosting service may have a cold start or temporary outage. |
| TV reports that the agent is offline | Start the Colab/Kaggle notebook cell. Confirm it reports `Authenticated to Render relay; control channel ready`. |
| Agent authentication fails | Confirm `RENDER_URL` points to the relay and `RELAY_SECRET` matches exactly on both Render and the notebook. Check for accidental whitespace. |
| TV password is rejected | Verify `BROWSER_PASSWORD` in Render. It is different from `RELAY_SECRET`. |
| Pairing PIN is rejected | Reconnect the TV to create a fresh PIN, then pair while that TV session is still active. |
| Black screen or playback error | Try `720p30`; verify Xvfb, FFmpeg `x11grab`, NVIDIA `h264_nvenc`, and TV H.264/MSE support. The stream intentionally stops if any required component is unavailable. |
| NVENC is unavailable | Check the notebook GPU and FFmpeg build. The `h264_nvenc` encode probe must pass; there is no alternate video transport. |
| Phone connects but game input is ignored | Check that the phone shows `DIRECT WEBRTC P2P · ACTIVE` and the controller diagnostics show a live ACK RTT. The current phone input path requires direct STUN-only P2P; TURN and WebSocket input fallback are disabled. Restrictive mobile carrier NATs can block direct P2P. Then verify the Colab log reports the Chromium Gamepad API shim and test GeForce NOW/game recognition. |
| Video is delayed or stutters | Try `720p30`, reduce other network traffic, use a stable network connection, and inspect notebook and Render logs. Internet latency cannot be eliminated by a setting. |
| Notebook disconnects | Restart the notebook agent and reconnect the TV. GPU allocation and notebook session duration are controlled by the notebook platform. |
| GHCR image publish fails with `permission_denied: write_package` | The Docker build may have completed, but the existing package denied the repository token. Open the [container package settings](https://github.com/users/MohammedRiyashB/packages/container/cloud-chrome-browser), use **Manage Actions access**, add `MohammedRiyashB/cloud-chrome-browser` with **Write** access, then rerun the [GHCR publishing workflow](https://github.com/MohammedRiyashB/cloud-chrome-browser/actions/workflows/publish-ghcr.yml). Package visibility (Public/Private) is a separate setting; do not add a personal access token to source code. |

## 📡 Useful live endpoints

| Service | Link |
|---|---|
| TV viewer | [cloud-chrome-browser.onrender.com](https://cloud-chrome-browser.onrender.com/) |
| Phone controller | [Open controller](https://cloud-chrome-browser.onrender.com/controller) |
| Relay health | [Open `/healthz`](https://cloud-chrome-browser.onrender.com/healthz) |
| Repository | [GitHub source](https://github.com/MohammedRiyashB/cloud-chrome-browser) |
| CI checks | [GitHub Actions](https://github.com/MohammedRiyashB/cloud-chrome-browser/actions) |
| Releases | [Latest releases](https://github.com/MohammedRiyashB/cloud-chrome-browser/releases) |

The health endpoint reports relay and connection-state indicators. It does not certify that a particular TV can play the stream or that a particular GeForce NOW session will accept the emulated gamepad.

## 📝 What to include in a bug report

Please include:

1. **Environment:** TV model/browser or phone/browser, operating system, and whether you used Colab or Kaggle.
2. **Version:** release tag or commit, and whether you are using the hosted relay or a local build.
3. **Expected result:** what you thought should happen.
4. **Actual result:** what happened, including the exact visible error where possible.
5. **Reproduction steps:** the smallest sequence that reliably causes the problem.
6. **Redacted diagnostics:** relevant timestamps and error messages, with secrets and personal information removed.

Before opening an issue, search existing [issues](https://github.com/MohammedRiyashB/cloud-chrome-browser/issues) to avoid duplicates.

## 🔒 Protect your account and session

**Never publish any of the following:**

- `BROWSER_PASSWORD` or `RELAY_SECRET`.
- GitHub access tokens, deployment credentials, cookies, or session headers.
- Active six-digit TV pairing PINs.
- Private notebook URLs, personal account details, or unredacted logs containing them.

If a secret may have been exposed, rotate it immediately in the relevant service and restart the affected session. For a suspected vulnerability, stop testing and use the private process in [SECURITY.md](SECURITY.md).

## ⚠️ Compatibility and support limits

Cloud Chrome is an experimental remote-browser and streaming project. It is not an official NVIDIA GeForce NOW client, a certified Samsung TV app, or a native Xbox controller implementation.

- When the notebook exposes `/dev/uinput`, the agent creates an OS-level virtual Xbox 360-compatible input device. If not, the browser Gamepad API bridge is used.
- GeForce NOW controller recognition, DRM, and device-specific playback must be tested on the target hardware.
- Capture FPS is a target, not a guaranteed display or game frame rate.
- Input acknowledgements do not represent complete game-to-display latency; zero-millisecond internet latency is not possible.
- The current architecture targets an experimental single active TV viewer and an authenticated notebook agent, not a multi-tenant production fleet.
- Notebook runtimes, free hosting availability, GPU assignment, and network performance are outside the project's control.

## ⏱️ Response expectations

Cloud Chrome is maintained on a best-effort basis. There is no paid support desk, guaranteed response time, or service-level agreement. Provide clear reproduction steps so issues can be assessed efficiently.

## 📚 More project documentation

- [README](README.md) — overview, deployment, configuration, and troubleshooting.
- [CHANGELOG](CHANGELOG.md) — release history.
- [Contribution guide](CONTRIBUTING.md) — development setup and pull-request process.
- [Security policy](SECURITY.md) — private vulnerability reporting.
- [Code of Conduct](CODE_OF_CONDUCT.md) — community expectations.
- [Project acknowledgements](CONTRIBUTORS.md) — tools, services, AI assistants, and technologies.

<div align="center">

**Thanks for using Cloud Chrome and helping improve it.**

</div>