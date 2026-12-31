# Architecture

The project is a Windows 11 Cloud PC, not a remote Chromium browser.

## Components

| Component | Responsibility | Current status |
|---|---|---|
| Linux VM host | QEMU/KVM, UEFI, TPM 2.0 and Windows guest | Diagnostics and initial command builder only |
| Render control plane | Health, session metadata and future signalling | Health/status and static client routes |
| TV client | Desktop video and USB mouse | UI shell only |
| Phone client | Keyboard/text input | UI shell only |
| Desktop gateway | Authenticated video and input transport | Not implemented |

## Traffic boundaries

- Desktop pixels should travel from the VM host through an authenticated gateway to the TV.
- Mouse events should originate at the TV and be applied to the guest pointer.
- Phone keyboard events should be sent separately to the guest keyboard.
- Render should coordinate sessions; it should not be the high-bandwidth video relay by default.
- QEMU VNC/QMP and host management sockets must remain loopback-only.

## Host requirements

A useful Windows 11 guest requires hardware virtualization (KVM), sufficient RAM/CPU/disk, UEFI firmware, TPM 2.0 and a supported Windows installation image. The presence of an NVIDIA T4 does not guarantee GPU passthrough into a QEMU Windows guest.

## Milestones

1. Validate host capability and VM persistence.
2. Implement reliable Windows 11 VM creation, UEFI/Secure Boot and TPM 2.0.
3. Boot and install Windows, then configure guest drivers and remote display.
4. Implement an authenticated desktop gateway and TV mouse path.
5. Implement the phone keyboard channel, clipboard and reconnect handling.
6. Validate latency, multi-session isolation, backups and operational limits.
