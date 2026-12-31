# Windows 11 Cloud PC architecture

```mermaid
flowchart LR
  TV[TV browser: desktop video + USB mouse] --> GW[Authenticated desktop gateway]
  PHONE[Phone: keyboard UI] -->|key events| GW
  GW --> VM[Windows 11 QEMU VM]
  COLAB[Colab worker: QEMU + KVM] --- VM
  RENDER[Render control plane: auth + session + signalling] -. session metadata .-> GW
```

## Data paths
- Desktop video: VM display -> authenticated gateway -> TV only.
- Mouse: TV -> gateway -> VM pointer device.
- Keyboard: phone -> authenticated event endpoint -> VM keyboard device.
- Session control: TV/phone/worker -> Render control plane.

## Security
- Use short-lived, per-session credentials.
- Bind QMP, VNC and the VM management socket to loopback only.
- Validate origin, session membership, message size and event rate.
- Do not expose a raw QEMU monitor or unauthenticated noVNC endpoint.
- Never put passwords, ISO URLs requiring credentials, or relay secrets in Git.

## Current implementation boundary
The host diagnostics and VM command builder are implemented here. A production-grade browser gateway, Windows guest clipboard integration, persistent storage, TURN relay and multi-user isolation are separate milestones and must not be advertised as complete.
