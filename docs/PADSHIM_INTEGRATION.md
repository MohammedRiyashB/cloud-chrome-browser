# PadShim integration

Cloud Chrome now vendors the PadShim upstream project and loads a Cloud Chrome-adapted PadShim runtime inside Playwright Chromium.

## Upstream project

- Source repository: https://github.com/ryoxffxi/padshim
- Vendored snapshot: [third_party/padshim](../third_party/padshim)
- Upstream license: GPL-3.0; the original license and notices are retained in `third_party/padshim/LICENSE`.
- The original extension sources, settings UI, documentation, changelog and privacy information are retained under `third_party/padshim`.

## Runtime integration

The production notebook agent does not install a desktop Chrome extension. Playwright launches a managed Chromium app window, with extension loading disabled. PadShim's Manifest V3 service worker, toolbar popup and `chrome.storage` bridge therefore cannot run as a normal installed extension in this environment.

Instead, `server.py` loads `third_party/padshim/cloud-chrome-shim.js` as a Playwright init script. This is the Cloud Chrome-adapted PadShim runtime: it retains PadShim's Gamepad API implementation and keyboard/mouse profiles while exposing `window.__cloudSetGamepad(packet)` for the existing phone-to-agent WebRTC input path. Its local settings fallback is used because the extension storage API is not present.

## Controller data path

`Phone touch controls → WebRTC DataChannel → Render relay → notebook agent → Playwright frame bridge → PadShim Gamepad API → GeForce NOW`

The adapted runtime exposes a standard-mapped Xbox 360-style controller with the Xbox vendor/product ID, four axes, 17 buttons, analog LT/RT pressure, change-based timestamps, and preserved physical-controller slots. The phone's normalized state is merged into the same PadShim Gamepad API surface.

The native Linux uinput backend remains preferred when the notebook host exposes a real writable `/dev/uinput`. Otherwise, the browser Gamepad API path is used; it is not a kernel-level Xbox device.

## Verification boundary

Repository tests validate source contracts and input routing. They do not prove that the live GeForce NOW client detects the controller or that a specific game responds. That final result requires a running Colab/Kaggle agent, an active Render relay, a paired phone, and an actual GeForce NOW game session.
