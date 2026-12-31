# Architecture

```mermaid
flowchart LR
 TV[TV browser / H.264 video + mouse]
 PH[Phone browser / keyboard + clipboard]
 R[Render control plane / sessions + signaling]
 H[Authorized Linux host / WebRTC agent + QMP]
 V[Windows 11 guest / QEMU-KVM]
 T[Optional coturn relay]
 TV <-->|HTTPS/WSS| R
 PH <-->|HTTPS/WSS| R
 H <-->|WSS signaling| R
 TV <-->|WebRTC DTLS-SRTP| H
 PH <-->|WebRTC DTLS data| H
 TV -. optional .-> T
 PH -. optional .-> T
 H -->|QMP + Xvfb capture| V
```

## Responsibilities

| Part | Function |
|---|---|
| Render control plane | Session API, role tokens, WebSocket signaling, host telemetry |
| Linux host | Xvfb, QEMU/KVM, swtpm, VM storage, desktop capture and WebRTC |
| Windows guest | Windows 11 x64, Q35, UEFI Secure Boot, TPM 2.0 |
| TV browser | H.264 receive, pointer, button, wheel input |
| Phone browser | Live text, key events, shortcuts, clipboard |
| Monitoring | CPU, RAM, GPU, encoder, capture/decoded FPS, bitrate and RTT |

## Boot and storage

1. Require writable `/dev/kvm`, QEMU, qemu-img, swtpm, SDL/Xvfb/xdotool and a Secure-Boot OVMF CODE/VARS pair.
2. Restore the last complete generation to fast local storage.
3. Create a dynamically allocated qcow2 disk on first boot.
4. Start swtpm TPM 2.0 and boot QEMU with Q35, SMM, Secure Boot pflash, TPM TIS, SATA disk, e1000e network, USB tablet and keyboard.
5. The first boot attaches the Windows ISO. Future boots omit the ISO and start from the qcow2 disk.
6. Only after Windows confirms shutdown does QEMU exit and the host checkpoint disk, UEFI variables and TPM state as one immutable generation.

The guest uses generic VGA. GPU passthrough is not configured. Windows audio is routed through QEMU HDA to a PulseAudio null sink and captured as a WebRTC audio track. The live aiortc H.264 sender is software encoded; an NVENC capability probe is diagnostic only.

## Data flow

Render carries small signaling messages only. The host and clients negotiate WebRTC; media travels directly when possible or through configured TURN. The TV creates video/audio receive transceivers, a reliable input data channel and an unordered no-retransmit pointer channel. The host coalesces stale pointer updates and prioritizes key/button events. The phone creates a separate keyboard/clipboard data channel. QMP is a local Unix socket. Clipboard text is typed through xdotool into the isolated QEMU display.

## Security and scale

Each session has separate host/TV/phone tokens; only hashes are retained. The browser sends the token in the first WebSocket authentication frame. TV/phone origins must match `CLOUDPC_ALLOWED_ORIGINS`. Input payloads have schemas, size limits and rate limits. WebRTC uses DTLS-SRTP/DTLS. Render state is process-local; a restart drops sessions. Add Redis/Valkey before scaling.

## Performance

The host tests NVENC with a real PyAV H.264 encode, otherwise uses software H.264. Host process metrics and browser WebRTC stats are measurements, not guarantees. T4 encoding does not imply Windows guest 3D GPU acceleration.
