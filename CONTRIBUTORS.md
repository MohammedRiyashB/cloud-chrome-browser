# Project Contributors, Tools & Technology Credits

This file recognises the people, AI assistants, services, development tools, and technologies that support the Cloud Chrome project.

> **Attribution note:** This is a project acknowledgements list, not GitHub's commit-contributor roster. GitHub's Contributors graph is generated from repository commit authorship. Listing a product or technology here does not mean its company or maintainers contributed code, endorsed this project, or partnered with the project. Roles below describe tools and technologies used, referenced, or relied on by the project; they are not claims of sponsorship.

## Human project maintainer

- **Mohammed Riyash B (MohammedRiyashB)** — project owner, maintainer, integration, and release responsibility.

## AI assistants

1. **ChatGPT (OpenAI)** — architecture discussion, troubleshooting, implementation planning, and documentation assistance.
2. **GitHub Copilot** — AI coding assistance and repository review support.

## Hosting, source control, and compute platforms

3. **GitHub** — source hosting, version control, issues, pull requests, and releases.
4. **GitHub Actions** — automated repository validation and release workflows.
5. **GitHub Container Registry (GHCR)** — published relay container image.
6. **Render** — hosted relay service and deployment platform.
7. **Google Colab** — notebook runtime for browser-agent execution and GPU experimentation.
8. **Kaggle Notebooks** — notebook runtime for browser-agent execution and GPU experimentation.
9. **NVIDIA** — GPU and NVENC hardware-encoding ecosystem used when available.

## Browser, packaging, and media tools

10. **Chromium** — browser engine launched by the remote browser agent.
11. **Playwright** — browser automation and Chromium lifecycle control.
12. **FFmpeg** — video/audio encoding and media processing.
13. **Docker** — container packaging for the relay service.

## Programming languages and Python libraries

14. **Python** — primary backend and agent programming language.
15. **FastAPI** — HTTP and WebSocket application framework.
16. **Uvicorn** — ASGI server.
17. **WebSockets** — real-time communication library and protocol support.
18. **aiortc** — WebRTC-related Python library dependency.
19. **PyAV** — media framework bindings used in the aiortc/FFmpeg ecosystem where installed.
20. **NumPy** — numerical array processing dependency.
21. **Pillow** — image processing and JPEG support.

## Runtime and automation utilities

22. **Ubuntu** — Linux environment used by automation and notebook runtimes.
23. **Node.js** — JavaScript tooling/runtime used where required by repository automation.
24. **Xvfb** — virtual X display for headless Chromium sessions.
25. **PulseAudio** — optional audio capture/runtime support.
26. **xdotool** — virtual-display input and window automation utility.

## Web and browser platform technologies

27. **WebRTC** — real-time communication technology in the browser/media ecosystem.
28. **Media Source Extensions (MSE)** — browser API used for streamed media playback.
29. **Gamepad API** — browser API used for the phone controller's browser-level gamepad emulation.

## Supporting service and media credit

30. **Google STUN services** — network address discovery support where configured by the WebRTC path.
31. **Unsplash** — source of illustrative README photography; images are not screenshots of Cloud Chrome.

---

## Important distinction

The list above contains **31 acknowledgements** across AI assistance, platforms, tools, libraries, and technologies. It does **not** represent 31 individual GitHub contributors. Only people or accounts whose commits are recognised by GitHub appear in the repository's Contributors graph.

Cloud Chrome is an independent project. Product names and trademarks belong to their respective owners. No affiliation, sponsorship, certification, or endorsement is implied.