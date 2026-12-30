# Changelog

## [Unreleased]

- Updated the notebook-agent runtime dependencies: FastAPI 0.170.7, Uvicorn 0.58.0, Playwright 1.66.1, NumPy 2.6.0, and Pillow 13.0.0.
- Updated relay dependencies: FastAPI 0.170.7, Uvicorn 0.58.0, and websockets 17.4; retained aiortc 1.18.0 because it is already current.
- Updated the relay container to the Python 3.15.3 slim Bookworm image.
- Added a dedicated test requirements file and updated HTTPX to 0.29.0.
- Expanded validation to Python 3.12 and 3.15, use Node.js 24, and verify the notebook-agent dependency set.
- Removed the unavailable Dependabot `dependencies` label so update PRs no longer emit label-creation warnings.

## [v2027.1.10] — 2026-12-30

- Hardened the Render relay and notebook-agent connection lifecycle.
- Added phone PIN pairing and browser Gamepad API emulation.
- Added sampled phone-to-agent acknowledgement timing.
- Reduced H.264 fragment/VBV buffering and bounded relay MSE buffering.
- Added TV Auto playback adaptation between 720p60 and 720p30.
- Added release checks for Python, browser JavaScript, relay integration and Docker image builds.

See [release notes](docs/releases/v2027.1.10.md) for verification scope and known limitations.
