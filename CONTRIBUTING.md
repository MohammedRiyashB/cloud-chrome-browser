# Contributing to Windows Cloud PC

This repository is a TV-first Windows 11 Cloud PC. The supported runtime is an authorized Linux x86_64 VM with writable KVM and persistent block storage. Kaggle and managed notebook environments that prohibit remote-desktop workloads are not supported.

## Areas for contributions

- QEMU/KVM Windows 11 lifecycle, UEFI Secure Boot and TPM 2.0.
- Persistent disk/NVRAM/TPM snapshots and recovery.
- WebRTC desktop video and audio quality.
- Low-latency TV mouse and phone keyboard/clipboard input.
- Session security, reconnects, TURN and operational monitoring.
- Tests, deployment automation and documentation.

## Development setup

```bash
git clone https://github.com/MohammedRiyashB/cloud-chrome-browser.git
cd cloud-chrome-browser
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-cloudpc.txt -r requirements-host.txt
```

For host integration, install QEMU, qemu-img, Secure-Boot OVMF, swtpm, Xvfb, xdotool, PulseAudio and FFmpeg using `sudo bash scripts/install_host_deps.sh`.

## Checks

```bash
python -m compileall -q cloudpc
python -m unittest discover -s cloudpc/tests -v
python scripts/check_frontend_js.py
python -m cloudpc.vm_host.diagnostics
```

Hardware checks require an authorized KVM VM. CI does not prove that a Windows guest boots or that a WAN stream sustains 1080p60.

## Pull requests

- Explain the problem and expected behavior.
- Add tests for protocol, lifecycle, audio, input and recovery changes.
- Never commit Windows ISOs, qcow2 disks, firmware variables, TPM state, API keys, session tokens or license keys.
- Do not claim NVENC, GPU passthrough, audio quality or frame-rate targets without an end-to-end hardware benchmark.
- Preserve the Kaggle host guard. Do not add a managed-notebook launcher for prohibited remote-desktop workloads.

See [README.md](README.md), [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md) and [KAGGLE.md](KAGGLE.md).
