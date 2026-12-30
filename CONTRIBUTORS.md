<div align="center">

<p>
  <img src="https://images.unsplash.com/photo-1757774636742-0a5dc7e5c07a?auto=format&fit=crop&w=1400&q=82" alt="Illustrative gaming display on a television; not a Cloud Chrome screenshot" width="48%">
  <img src="https://images.unsplash.com/photo-1728453788250-d5cc06ac5cae?auto=format&fit=crop&w=1400&q=82" alt="Illustrative game controller in front of a television; not a Cloud Chrome screenshot" width="48%">
</p>

<sub>Illustrative context photography only — these are not Cloud Chrome screenshots. Photos: <a href="https://unsplash.com/photos/television-screen-displaying-a-first-person-shooter-video-game-gHNUvoFxLwU">Andrey Matveev</a> · <a href="https://unsplash.com/photos/a-video-game-controller-sitting-in-front-of-a-tv-C6oEx8wBTw8">Jakub Żerdzicki</a> · <a href="https://unsplash.com/license">Unsplash License</a>.</sub>

# ✦ Cloud Chrome · People, Tools & Technology

**A project acknowledgement directory**

<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser"><img src="https://img.shields.io/badge/Project-Cloud_Chrome-172554?style=for-the-badge&logo=github&logoColor=white" alt="Cloud Chrome"></a>
<img src="https://img.shields.io/badge/Acknowledgements-31-0f766e?style=for-the-badge" alt="31 acknowledgements">
<a href="https://github.com/MohammedRiyashB/cloud-chrome-browser/graphs/contributors"><img src="https://img.shields.io/badge/GitHub_commit_contributors-view_graph-8957e5?style=for-the-badge" alt="View GitHub contributor graph"></a>

</div>

---

> **Important attribution note**
>
> This page recognises **31 tools, services, AI assistants, libraries, and technologies** used, referenced, or relied on during project development. It is not GitHub's commit-contributor roster. GitHub's Contributors graph is generated from recognised commit authorship. Listing a product here does not mean its company or maintainers wrote code for this repository, sponsored the project, or endorsed it.

## 👤 Project maintainer

| Name | Project role |
|---|---|
| **Mohammed Riyash B (`MohammedRiyashB`)** | Project owner, maintainer, integration, and release responsibility. |

## 🧠 AI assistants · 2

| # | Tool | Acknowledged role |
|---:|---|---|
| 1 | [ChatGPT](https://chatgpt.com/) · OpenAI | Architecture discussion, troubleshooting, implementation planning, and documentation assistance. |
| 2 | [GitHub Copilot](https://github.com/features/copilot) | AI coding assistance and repository review support. |

## ☁️ Platforms, hosting & compute · 7

| # | Platform | Acknowledged role |
|---:|---|---|
| 3 | [GitHub](https://github.com/) | Source hosting, version control, issues, pull requests, and releases. |
| 4 | [GitHub Actions](https://github.com/features/actions) | Automated repository validation and release workflows. |
| 5 | [GitHub Container Registry](https://ghcr.io/) | Published relay container image. |
| 6 | [Render](https://render.com/) | Hosted relay service and deployment platform. |
| 7 | [Google Colab](https://colab.research.google.com/) | Notebook runtime for browser-agent execution and GPU experimentation. |
| 8 | [Kaggle Notebooks](https://www.kaggle.com/code) | Notebook runtime for browser-agent execution and GPU experimentation. |
| 9 | [NVIDIA](https://www.nvidia.com/) | GPU and NVENC hardware-encoding ecosystem used when available. |

## 🌐 Browser, packaging & media tools · 4

| # | Tool | Acknowledged role |
|---:|---|---|
| 10 | [Chromium](https://www.chromium.org/) | Browser engine launched by the remote browser agent. |
| 11 | [Playwright](https://playwright.dev/) | Browser automation and Chromium lifecycle control. |
| 12 | [FFmpeg](https://ffmpeg.org/) | Video/audio encoding and media processing. |
| 13 | [Docker](https://www.docker.com/) | Container packaging for the relay service. |

## 🐍 Programming & Python ecosystem · 8

| # | Technology | Acknowledged role |
|---:|---|---|
| 14 | [Python](https://www.python.org/) | Primary backend and agent programming language. |
| 15 | [FastAPI](https://fastapi.tiangolo.com/) | HTTP and WebSocket application framework. |
| 16 | [Uvicorn](https://www.uvicorn.org/) | ASGI server. |
| 17 | [websockets](https://websockets.readthedocs.io/) | WebSocket client/protocol library used by the agent. |
| 18 | [aiortc](https://github.com/aiortc/aiortc) | WebRTC implementation dependency used by the browser/media pipeline. |
| 19 | [PyAV](https://pyav.org/) | Video/audio frame and media bindings used with the aiortc pipeline. |
| 20 | [NumPy](https://numpy.org/) | Numerical array handling for image/frame processing. |
| 21 | [Pillow](https://python-pillow.org/) | Image loading, conversion, and JPEG frame processing. |

## 🧰 Runtime & automation utilities · 5

| # | Tool | Acknowledged role |
|---:|---|---|
| 22 | [Ubuntu](https://ubuntu.com/) | Linux environment used by automation and notebook runtimes. |
| 23 | [Node.js](https://nodejs.org/) | JavaScript syntax validation in the CI workflow. |
| 24 | [Xvfb](https://www.x.org/releases/X11R7.6/doc/man/man1/Xvfb.1.xhtml) | Virtual X display for notebook-hosted Chromium sessions. |
| 25 | [PulseAudio](https://www.freedesktop.org/wiki/Software/PulseAudio/) | Optional audio capture/runtime support. |
| 26 | [xdotool](https://github.com/jordansissel/xdotool) | Virtual-display input and window automation utility. |

## 🧩 Browser & real-time technologies · 3

| # | Technology | Acknowledged role |
|---:|---|---|
| 27 | [WebRTC](https://webrtc.org/) | Real-time media technology used by the agent's media pipeline. |
| 28 | [Media Source Extensions](https://developer.mozilla.org/docs/Web/API/Media_Source_Extensions_API) | Browser API used for streamed media playback. |
| 29 | [Gamepad API](https://developer.mozilla.org/docs/Web/API/Gamepad_API) | Browser API used for phone-driven, browser-level gamepad emulation. |

## 🖼️ Supporting services & media · 2

| # | Service | Acknowledged role |
|---:|---|---|
| 30 | [Google STUN](https://developers.google.com/assistant/dfu/reference/rpc/google.stun) | Google's public STUN endpoint is configured for ICE address discovery in the WebRTC path. |
| 31 | [Unsplash](https://unsplash.com/) | Source of illustrative README and documentation photography; images are not product screenshots. |

## 🔎 How the project ecosystem fits together

```mermaid
flowchart TB
  AI["AI assistance<br/>ChatGPT · Copilot"] --> DEV["Project development<br/>Python · FastAPI · Playwright"]
  SRC["Source & automation<br/>GitHub · Actions · Docker · GHCR"] --> DEV
  DEV --> AGENT["Notebook browser agent<br/>Colab / Kaggle · Chromium"]
  GPU["Media acceleration<br/>NVIDIA · FFmpeg · PyAV · aiortc"] --> AGENT
  HOST["Hosted relay<br/>Render · WebSockets"] --> TV["TV viewer + phone controller"]
  AGENT <--> HOST
  WEB["Browser APIs<br/>MSE · Gamepad · WebRTC"] --> TV
```

## 🏷️ Recognition vs. GitHub contributor count

- **Acknowledgements on this page: 31.** This includes tools, services, libraries, AI assistants, and web technologies.
- **GitHub commit contributors:** view the live [Contributors graph](https://github.com/MohammedRiyashB/cloud-chrome-browser/graphs/contributors). It only counts accounts GitHub recognises from repository commits.
- **Human project maintainer:** listed separately above so that technology credits are not confused with authorship.

## ⚖️ Trademarks, independence & credit

Cloud Chrome is an independent project. All product names, logos, and trademarks belong to their respective owners. These acknowledgements describe the project's development environment and technology stack only; they do not imply a commercial relationship, official partnership, sponsorship, certification, or endorsement.

Credits reflect the project's known development and runtime context and may change as dependencies and infrastructure evolve. If a role or attribution needs correction, please open a documentation issue or pull request.

## 📚 Project links

- [README and setup guide](README.md)
- [Contribution guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Releases](https://github.com/MohammedRiyashB/cloud-chrome-browser/releases)
- [GitHub Contributors graph](https://github.com/MohammedRiyashB/cloud-chrome-browser/graphs/contributors)

<div align="center">

**Cloud Chrome · Built for experimentation. Credited with clarity.**

</div>