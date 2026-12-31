# Cloud PC implementation map

- `config`: host configuration and managed-runtime policy attestation.
- `vm_host`: KVM diagnostics, QEMU/Secure Boot/TPM, QMP and checkpoint storage.
- `security`: short-lived role-separated session token registry.
- `streaming`: screen capture, optional NVENC H.264 and telemetry.
- `control_plane`: Render session API and signaling only.
- `host_agent`: WebRTC negotiation, input and host metrics.
- `host_runtime`: Xvfb + Windows VM + host-agent lifecycle.
- `web/tv`: TV desktop display and mouse.
- `web/phone`: phone keyboard, shortcuts and clipboard.

Hardware integration still requires a real KVM host, installed Windows guest and end-to-end TV/phone testing.
