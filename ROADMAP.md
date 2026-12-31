# Roadmap

## V3 code implemented
- [x] Remove the old Chromium browser/gamepad stack.
- [x] QEMU/KVM Windows 11 boot command with Q35, UEFI Secure Boot and TPM 2.0.
- [x] Generation-based snapshots for qcow2 disk, UEFI NVRAM and TPM state after clean shutdown.
- [x] Render session API with independent host/TV/phone tokens and signaling-only traffic.
- [x] WebRTC host agent and TV/phone peer negotiation.
- [x] TV H.264 video track and PulseAudio 48 kHz stereo audio track.
- [x] Separate low-priority pointer channel, reliable keyboard/click/wheel channel and host-side pointer coalescing.
- [x] Phone live typing, special keys, shortcuts and clipboard text.
- [x] STUN/TURN configuration, reconnect handling, bounded events and rate limits.
- [x] CPU/RAM/multi-GPU, capture FPS/time, decoded FPS, bitrate, RTT, packet loss and audio jitter telemetry.
- [x] Unit tests, frontend syntax checks and CI.

## Known engineering gaps
- [ ] Integrate NVENC into the live aiortc sender (currently software H.264; probe is capability-only).
- [ ] Add adaptive bitrate/resolution based on measured RTT, loss and decode FPS.
- [ ] Add Redis/Valkey shared session state and durable session lifecycle.
- [ ] Add robust audio device health checks and end-to-end audio/video sync tests.
- [ ] Add a supported Windows guest display driver / vGPU path if the host provider supports it.
- [ ] Add optional Windows guest tools for resolution changes and graceful shutdown.
- [ ] Add end-to-end latency benchmark harness and network impairment tests.

## Required hardware verification
- [ ] Use a provider that explicitly permits this workload and exposes writable `/dev/kvm`.
- [ ] Install Windows 11 and verify Secure Boot + TPM 2.0 inside the guest.
- [ ] Verify persistent-volume restore after host restart.
- [ ] Test TV/phone WebRTC across the real WAN; deploy TURN if direct connectivity fails.
- [ ] Benchmark 720p60, 1080p60, audio quality and input latency on the actual host.
- [ ] Verify host shutdown/checkpoint and recovery.

Code presence and green CI do not prove provider compatibility, Windows boot, audio quality, GPU encoding or a stable FPS target.
