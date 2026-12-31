# Roadmap

## Code delivered in V2
- [x] Remove legacy Chromium/Playwright stack.
- [x] QEMU/KVM Windows 11 command with Q35, UEFI Secure Boot and TPM 2.0.
- [x] Persistent qcow2 + UEFI NVRAM + TPM generation checkpoints.
- [x] Render session API with independent host/TV/phone credentials and signaling.
- [x] WebRTC desktop stream, optional NVENC test/fallback, TV mouse and scroll.
- [x] Phone keyboard, shortcuts and clipboard input.
- [x] Reconnect, bounded event validation and browser-origin allowlist.
- [x] CPU/RAM/GPU, encoder, FPS, bitrate and RTT telemetry.
- [x] Unit tests, frontend syntax checks and authorized Colab launcher.

## Hardware verification still pending
- [ ] Run `doctor` on the selected provider and confirm writable `/dev/kvm`.
- [ ] Install Windows 11 and verify Secure Boot + TPM 2.0 inside the guest.
- [ ] Test restore from an actual VM snapshot on the selected durable mount.
- [ ] Validate TV/phone WebRTC across the real WAN; add TURN if needed.
- [ ] Benchmark 1080p60 and input latency; tune based on actual metrics.
- [ ] Add Redis/Valkey shared session state before horizontal scaling.
- [ ] Evaluate supported vGPU/passthrough only on a provider that exposes it.
- [ ] Add audio capture/forwarding if required.

Code presence is not proof of provider compatibility. Only mark hardware items complete after a real Windows guest and TV/phone session pass.
