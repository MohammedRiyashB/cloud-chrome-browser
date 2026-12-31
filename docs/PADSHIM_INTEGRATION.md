# PadShim-compatible GeForce NOW gamepad bridge

Cloud Chrome uses the PadShim approach at the Gamepad API boundary, adapted for this project's phone-to-agent WebRTC input pipeline.

## Upstream project

- Project: https://github.com/ryoxffxi/padshim
- Upstream source reviewed: `extension/shim.js`, `extension/manifest.json`, `extension/bridge.js`, and `extension/sw.js`
- Upstream license: GPL-3.0 (see the upstream repository's LICENSE).

## Why the Chrome extension is not loaded directly

PadShim is a Manifest V3 desktop-browser extension. Its service worker, extension storage bridge, toolbar popup, and options page require the Chrome extension runtime. Cloud Chrome runs Playwright-managed Chromium in a remote notebook and launches it with extensions disabled; the phone controller already supplies normalized input over WebRTC. Installing the complete extension would therefore not make its extension UI or service worker work in this runtime.

Instead, Cloud Chrome independently implements the relevant browser-facing contract in `server.py`. No PadShim source files are copied into this repository.

## Integrated compatibility behavior

- Standard-mapped virtual Xbox 360-style Gamepad API object.
- Xbox 360 vendor/product identifiers in the exposed controller ID.
- Stable controller and button object identities between polls.
- Four axes and 17 buttons; analog LT/RT retain pressure values and use analog pressed/touched thresholds.
- Gamepad connected/disconnected events on connection transitions.
- Timestamp changes only when the received controller state changes.
- Physical controllers are retained in subsequent Gamepad API slots instead of being overwritten by the virtual pad.
- Existing native Linux uinput backend remains preferred when the host really exposes a writable `/dev/uinput`; otherwise the in-Chromium bridge is used.

## Data path

`Phone touch controls → WebRTC DataChannel → Render relay → notebook agent → Playwright frame bridge → GeForce NOW Gamepad API`

This is a browser Gamepad API compatibility layer, not a kernel-level Xbox device. It cannot force GeForce NOW or every game to accept an emulated browser controller. Live GeForce NOW detection and actual in-game response still require an end-to-end session test.
