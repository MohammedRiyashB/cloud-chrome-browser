# Changelog

## 2.0.0 — Windows 11 Cloud PC foundation

- Removed the previous Chromium browser, notebook agent, gamepad implementation and browser-stream relay.
- Replaced the Render container entrypoint with a minimal Windows Cloud PC control-plane shell.
- Added TV and phone client routes, health/status endpoints and focused Cloud PC tests.
- Preserved the VM-host diagnostics, QEMU command builder and bounded input-event protocol.
- Documented that Windows boot, authenticated streaming and live input remain unfinished.
