# Roadmap

## Phase 1 — Repository reset
- [x] Remove the Chromium browser, Playwright agent, gamepad shim and old browser relay.
- [x] Keep a minimal Render control-plane service and a Windows Cloud PC client shell.
- [x] Add Cloud PC-only validation tests.

## Phase 2 — Windows VM host
- [ ] Verify `/dev/kvm` availability on the selected host.
- [ ] Provision QEMU, OVMF, `swtpm` and a durable VM disk.
- [ ] Add complete UEFI, Secure Boot and TPM 2.0 device wiring.
- [ ] Boot and install Windows 11 x64; validate guest drivers and restart persistence.

## Phase 3 — Remote desktop
- [ ] Select and integrate an authenticated desktop transport.
- [ ] Keep VNC/QMP and all management sockets private.
- [ ] Deliver the desktop stream to the TV browser.
- [ ] Forward TV USB mouse input to the guest.

## Phase 4 — Phone keyboard
- [ ] Build a secure phone-to-guest keyboard/text channel.
- [ ] Add clipboard paste, key-up recovery and reconnect behavior.
- [ ] Keep video on the TV; phone sends input only.

## Phase 5 — Reliability
- [ ] Add short-lived per-session credentials, isolation and rate limits.
- [ ] Add TURN/fallback networking where required.
- [ ] Test latency, session cleanup, backups and provider limits.

No phase is considered complete from static tests alone. A running Windows guest and end-to-end TV/phone input must be verified on the actual host.
