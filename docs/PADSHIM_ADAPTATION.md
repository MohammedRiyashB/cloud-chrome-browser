# PadShim-style Gamepad API integration

Cloud Chrome uses an independently implemented browser Gamepad API bridge inspired by the documented approach used by PadShim. No PadShim source files are copied into this repository; Cloud Chrome remains under its existing Apache-2.0 project license.

## Input path

Phone touchscreen → authenticated WebRTC DataChannel (with the existing WebSocket fallback) → Render relay → Colab/Kaggle browser agent → Playwright Chromium → GeForce NOW web client.

The browser agent installs the virtual controller at document start through Playwright's browser context. The same initialization is applied to GFN's main document and newly created frames. Incoming state packets update a stable Gamepad object exposed through `navigator.getGamepads()`.

## Standard controller layout

- Axes 0–3: left X, left Y, right X, right Y.
- Buttons 0–3: A, B, X, Y.
- Buttons 4–7: LB, RB, LT, RT. LT and RT retain analog values from 0 to 1.
- Buttons 8–11: Back, Start, L3, R3.
- Buttons 12–15: D-pad up, down, left, right.
- Button 16: Guide.

The phone page tracks simultaneous active pointers on buttons and D-pad directions. Both analog sticks remain independently tracked, and all state is clamped to finite standard Gamepad API ranges.

## Native device and browser fallback

A real writable `/dev/uinput` character device may be used when the host kernel already provides one. The application does not create fake device nodes or attempt to install host kernel modules from the notebook container. When native uinput is absent, the Playwright-owned Gamepad API shim is the supported path.

## Scope and verification

This bridge is for GeForce NOW running in the Cloud Chrome Chromium browser. It does not create an operating-system Xbox device and cannot inject into GeForce NOW's separate Android, Android TV, or other native applications. The JavaScript Gamepad API is a compatibility shim; games may still apply their own browser/controller checks. Confirm the final behavior inside a real GFN game after deployment.

The existing `/gamepad-test` page verifies the phone relay and standard input packet. The server health endpoint reports the selected backend and the standard 17-button/4-axis protocol; that status does not by itself prove a game accepted the input.
