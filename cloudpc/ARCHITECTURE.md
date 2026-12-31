# Cloud PC implementation map

- `config`: host configuration and fail-closed provider policy checks.
- `vm_host`: KVM diagnostics, QEMU Secure Boot/TPM, QMP, input and checkpoint storage.
- `security`: short-lived role-separated session token registry.
- `streaming`: desktop capture, PulseAudio audio capture and NVENC capability probe.
- `host_agent.py`: authenticated WebRTC negotiation, input queue and telemetry.
- `host_runtime.py`: Xvfb, PulseAudio, Windows VM and host-agent supervision.
- `control_plane.py`: Render session API and signaling only.
- `web/tv`: TV desktop display, mouse, audio and client telemetry.
- `web/phone`: phone keyboard, shortcuts and clipboard.

The live aiortc H.264 sender is currently software encoded; NVENC is capability-probed but not wired into the sender. Hardware integration still requires a real KVM host, installed Windows guest and end-to-end TV/phone/audio testing.
