# Windows 11 Cloud PC

A TV-first Windows 11 Cloud PC project. The intended setup uses a Linux VM host (initially tested for capability on Google Colab), a TV browser for the desktop view and USB mouse, and a phone browser as a wireless keyboard.

> **Current status: architecture foundation only.** The repository cleanup removes the previous Chromium browser, streaming agent, and gamepad stack. The Windows VM boot flow and authenticated remote-desktop gateway are not yet complete. The hosted Render service currently provides a health/status endpoint and UI shells only.

## Architecture

```mermaid
flowchart LR
  TV["TV browser<br/>desktop view + USB mouse"] --> GW["Authenticated desktop gateway<br/>planned"]
  PHONE["Phone browser<br/>keyboard"] --> GW
  GW --> VM["Windows 11 VM<br/>QEMU/KVM"]
  HOST["Linux VM host<br/>Colab capability check"] --- VM
  RENDER["Render control plane<br/>health + session coordination"] -. metadata .-> GW
```

- **VM host:** QEMU/KVM, UEFI, TPM 2.0, Windows 11 x64 ISO and durable VM disk.
- **TV client:** desktop video and mouse interaction stay on the TV.
- **Phone client:** keyboard/text events only; it does not receive a second desktop video stream.
- **Render:** public control-plane shell. Raw desktop video and QEMU management sockets must never be exposed through it.

## Repository map

- `cloudpc/vm_host/` — host diagnostics and QEMU command builder.
- `cloudpc/protocol/` — bounded input-event validation.
- `cloudpc/web/tv/` — TV client shell.
- `cloudpc/web/phone/` — phone keyboard shell.
- `cloudpc/control_plane.py` — Render health/status service and static client routes.
- `cloudpc/tests/` — unit tests.

## Start the Render control-plane locally

```bash
python -m pip install -r requirements-cloudpc.txt
uvicorn cloudpc.control_plane:app --host 0.0.0.0 --port 10000
```

Open `/` for the TV shell, `/phone` for the keyboard shell, `/healthz` for process health, and `/api/status` for capability status.

## Check a Linux/Colab host

Run the diagnostics from the repository root:

```bash
python -m cloudpc.vm_host.diagnostics
```

Proceed only when `/dev/kvm` is readable/writable and QEMU, `qemu-img`, `swtpm`, and OVMF firmware are present. A Colab T4 GPU does **not** imply Windows GPU passthrough or KVM availability. Colab sessions are temporary; keep VM data on storage you control and verify that the intended workload is permitted by the provider.

## What is not ready yet

- Creating and booting a complete Windows 11 VM with UEFI, Secure Boot and TPM 2.0.
- Installing and configuring Windows guest drivers and guest tools.
- An authenticated, encrypted desktop-stream gateway.
- TV mouse-to-guest and phone keyboard-to-guest event transport.
- Clipboard synchronization, reconnect handling, TURN support and per-user isolation.
- Durable VM disk storage, backups and session lifecycle management.

The Render `/healthz` endpoint only confirms that the control-plane process is running. It does not confirm that a Windows VM has booted or that a remote desktop is available.

## Security

Never publish VNC, QMP, the VM monitor socket, or an unauthenticated desktop gateway. Use short-lived session credentials, origin checks, input rate limits and isolated VM storage before enabling remote access. See [SECURITY.md](SECURITY.md).
