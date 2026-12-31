# Changelog

## 3.1.0 — WebRTC audio and low-latency input
- Added authenticated aiortc host agent and peer negotiation through Render signaling.
- Added QEMU HDA output, PulseAudio loopback and 48 kHz stereo WebRTC audio.
- Added a separate unreliable pointer channel, host-side pointer coalescing and serialized reliable keyboard/click/wheel input.
- Added STUN/TURN retrieval, reconnect behavior and host/client telemetry.
- Added streaming/audio tests and corrected CI/frontend validation.
- Added a fail-closed Kaggle host guard and removed the managed notebook launcher.

## 3.0.0 — Windows Cloud PC V2
- Added Windows 11 QEMU/KVM boot path with UEFI Secure Boot and TPM 2.0.
- Added clean-shutdown generation snapshots for disk, UEFI variables and TPM state.
- Added authenticated role sessions and Render signaling-only control plane.
- Added TV and phone client foundations, host diagnostics, installer and tests.
- Real-host KVM, Windows install, GPU encoding, audio and end-to-end FPS require hardware verification.
