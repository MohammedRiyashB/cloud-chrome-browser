# Cloud PC architecture (Windows 11)

This directory is the Windows 11 Cloud PC track. It is intentionally isolated from the existing Chromium agent until the VM host passes its capability checks.

## Components
- `vm_host/`: managed notebook/Linux host diagnostics and QEMU lifecycle.
- `protocol/`: versioned, bounded keyboard/mouse event contracts.
- `web/tv/`: TV viewer shell; video and mouse remain on the TV.
- `web/phone/`: phone keyboard shell; sends keyboard events only.
- Render remains the public control plane (auth, session registration and signalling); it must not carry raw desktop video.
- Colab is an ephemeral VM worker, not persistent storage or an always-on server.

## First-run order
1. Run `python -m cloudpc.vm_host.diagnostics` in the Colab runtime.
2. Continue only when KVM, QEMU, OVMF, swtpm and required disk space are available.
3. Obtain a genuine Windows 11 x64 ISO from Microsoft and upload it to the runtime.
4. Create a VM disk and install Windows interactively using the documented QEMU command.
5. Expose the desktop through an authenticated gateway. Never bind QEMU VNC/QMP directly to a public interface.

## Reality checks
- A T4 GPU does not imply Windows GPU passthrough.
- Without `/dev/kvm`, QEMU software emulation may be too slow for a usable desktop.
- Colab sessions are temporary and can disconnect or be reclaimed. Do not store the only copy of a VM disk in `/content`.
- Windows licensing/activation is the user's responsibility.
- This is a staged architecture. A passing static test does not prove that a Windows VM can boot in a particular Colab session.
