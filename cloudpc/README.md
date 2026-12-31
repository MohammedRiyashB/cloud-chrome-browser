# Windows Cloud PC host

This is a self-hosted Windows 11 VM system. It is not supported on Kaggle notebooks or other managed notebook services that prohibit remote desktop / general-purpose VM workloads.

## Linux host prerequisites

- x86_64 Linux with writable `/dev/kvm`
- QEMU system x86, qemu-img, Secure-Boot OVMF and swtpm
- Xvfb, xdotool, PulseAudio and PulseAudio utilities
- Python 3.11+ with `requirements-cloudpc.txt` and `requirements-host.txt`
- Persistent block storage for the qcow2 system disk, OVMF variables and TPM state

Install packages with `sudo bash scripts/install_host_deps.sh`, then run `python -m cloudpc.vm_host.cli doctor`.

## Runtime

Create a session using `python -m cloudpc.session_cli --control-plane https://cloud-chrome-browser.onrender.com`. Set the host token and paths, then run `python -m cloudpc.host_runtime --control-plane https://cloud-chrome-browser.onrender.com --session-id SESSION`. Supply `--iso /path/to/Windows11.iso` only for first install; subsequent boots use the existing qcow2 disk.

## Stream and input

- TV gets a WebRTC H.264 video track and 48 kHz stereo Opus audio track.
- TV mouse movement uses a separate unordered, no-retransmit data channel. Stale pointer positions are coalesced on the host.
- Mouse buttons, wheel and phone keyboard/clipboard use a reliable channel and a serialized input worker.
- Render is signaling-only; video and audio do not pass through Render.
- NVENC is probed, but live aiortc H.264 hardware encoding is not integrated yet. Current live sender is software encoded.
- 0 ms end-to-end latency is impossible. Measure RTT, decode FPS, jitter and packet loss on the actual network.

## Persistence

Use a real persistent block volume mounted outside the ephemeral working directory. Checkpoints include the qcow2 disk, UEFI variables and TPM state after a confirmed clean Windows shutdown. Notebook output storage is not a suitable Windows system disk.
