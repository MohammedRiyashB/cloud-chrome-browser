# Changelog

## 1.0.1 — 2026-09-29

- Fullscreen: the PadShim bar, settings panel, tooltips and messages stay visible. GeForce NOW and Xbox Cloud Gaming put a container, not the page, in fullscreen; PadShim now moves its interface into it and back out.
- Optional sites (Xbox Cloud Gaming and the others): the virtual controller announces itself when the page loads and each time PadShim is switched back ON, and announces its removal when switched OFF. Xbox Cloud Gaming counts it as connected before a game starts, even when PadShim is switched ON after the page has loaded, instead of asking to connect a controller. No button press is simulated. GeForce NOW keeps its 1.0.0 behavior.
- Clicking the PadShim bar during a game no longer presses the trigger bound to that mouse button.
- Wooting over WebHID (beta): typing on a site's menus no longer moves the virtual sticks; analog keys only drive the controller while a game is streaming.
- Settings page: optional link to support the project (Ko-fi).
- `test/bench.html`: test page for the shim (fake stream, fullscreen container, Xbox Cloud Gaming controller detection).

## 1.0.0 — 2026-09-03

First public release. License: GPL-3.0.

- Virtual Xbox 360 controller for GeForce NOW in the browser, built from keyboard + mouse.
- Two profiles with their own bindings: **Racing** (Forza Horizon defaults: W/S throttle-brake, A/D steer, Space handbrake, E/Q shift, Shift clutch, R rewind, Tab camera, H horn, arrows look) and **Stick** (WASD left stick, left/right click RT/LT, Space A, Ctrl/C B, R/F/E X, 1/2 Y, Q LB, G RB, Shift sprint, V melee, middle click ping, Tab/M View, Enter Menu).
- Mouse camera on the right stick with one capture/release key (`]` by default, `$` on AZERTY). Nothing is captured on click; Esc is never bound.
- Wooting analog keyboards: gamepad mode (Gamepad API, 4-step calibration) and direct analog reading (WebHID, keyboard in its normal profile, beta).
- In-game panel (⚙), toolbar popup and full settings page; changes apply live; tooltips on every setting.
- Only active while a game is streaming; fully inert when switched OFF.
- Key labels follow the real keyboard layout (AZERTY, QWERTY, QWERTZ…).
- Optional sites: Xbox Cloud Gaming, Amazon Luna, Boosteroid, Blacknut or any domain, enabled one by one from the settings page (Chrome asks for that site only). "Always active" mode for browser games without a video stream.
- No data collection. Settings stay in the browser (chrome.storage.local).
