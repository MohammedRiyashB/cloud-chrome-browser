# Support

This project is currently an experimental Windows 11 Cloud PC foundation.

Before opening an issue, include:
- Host provider and runtime type.
- Output of `python -m cloudpc.vm_host.diagnostics`.
- Whether `/dev/kvm` is available and readable/writable.
- QEMU, OVMF and `swtpm` versions.
- The exact command and sanitized error output.

Do not post passwords, access tokens, private session URLs or personal Windows license keys.

The Render status endpoint reports only whether the control-plane process is alive. It does not mean a Windows VM or remote desktop session is ready.
