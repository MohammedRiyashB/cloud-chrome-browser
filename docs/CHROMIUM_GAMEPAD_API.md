# Chromium Gamepad API bridge

Cloud Chrome's phone interface publishes a standard Xbox-style state packet
through the authenticated Render relay. The Colab agent selects one of two
backends:

1. **Native Linux uinput**, only when the host already exposes a real writable
   `/dev/uinput` character device and the agent successfully opens it.
2. **Chromium Gamepad API bridge**, when native uinput is missing or inaccessible.

The fallback never creates a fake device node. It installs a JavaScript Gamepad
API shim in the Chromium instance that is running the GeForce NOW **browser
client**.

## How the browser bridge works

Before navigating to `https://play.geforcenow.com/`, Playwright registers the
shim with `BrowserContext.add_init_script`. It therefore runs at document
start in the top-level page and child frames.

The shim exposes one stable virtual Xbox 360-style object in Gamepad slot 0,
with `mapping = "standard"`. It preserves any other physical gamepads the
browser can already enumerate. Python sends the latest normalized controller
state through `window.__cloudSetGamepad(packet)`; the server verifies that
`navigator.getGamepads()` was actually overridden before reporting the frame
as active. A frame navigation triggers replay of the latest state.

On connection transitions, the shim emits `gamepadconnected` or
`gamepaddisconnected`. A disconnect sends zero values for all axes and
buttons before the WebRTC data channel is closed.

## Standard mapping

| Index | Control | Index | Control |
|---:|---|---:|---|
| 0 | A | 9 | Start |
| 1 | B | 10 | Left stick click (L3) |
| 2 | X | 11 | Right stick click (R3) |
| 3 | Y | 12 | D-pad Up |
| 4 | LB | 13 | D-pad Down |
| 5 | RB | 14 | D-pad Left |
| 6 | LT (analog) | 15 | D-pad Right |
| 7 | RT (analog) | 16 | Guide |
| 8 | Back / View | | |

Axes 0–1 are the left stick (X/Y); axes 2–3 are the right stick (X/Y).
Triggers are exposed as analog GamepadButton values from 0 to 1.

## Boundaries and verification

This is a browser-level Gamepad API object, not an operating-system gamepad.
It applies to GeForce NOW running in the Chromium browser managed by Cloud
Chrome. It does not inject a controller into the native GeForce NOW Android or
TV application. GeForce NOW may change its browser client, and a website can
choose not to use the standard browser Gamepad API. Verify with
`/gamepad-test` and an actual game before treating gameplay input as confirmed.

[PadShim](https://github.com/ryoxffxi/padshim) is GPL-3.0. This repository's
bridge is an independent implementation of the public browser Gamepad API
approach; PadShim extension source is not copied or bundled here. Cloud
Chrome's repository license remains unchanged.
