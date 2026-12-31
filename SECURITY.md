# Security Policy

## Current boundary

This repository is an experimental Windows 11 Cloud PC foundation. Its hosted service currently exposes a health endpoint, a status endpoint and static UI shells. It does not yet expose a working desktop stream or remote input gateway.

## Before remote access is enabled

- Keep QEMU VNC, QMP, monitor sockets and host management interfaces bound to loopback/private interfaces.
- Require short-lived, per-session credentials for TV and phone clients.
- Validate session membership, request origin, message size and event rate.
- Use TLS for every public connection and rotate session secrets.
- Isolate each VM, its disk and its management sockets from other users.
- Do not put passwords, API keys, access tokens or private ISO URLs in Git or notebook output.
- Keep backups of VM disks outside ephemeral notebook storage.

## Report a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository maintainer privately through GitHub's security reporting feature.
