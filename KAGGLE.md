# Kaggle is not a supported Cloud PC host

This repository's Windows Cloud PC is a remote desktop / virtual machine hosting workload. Kaggle's Acceptable Use Policy says Kaggle compute must be used for ML/data-science activity and lists activity unrelated to ML data science and server farming as prohibited resource abuse.

Official policy: https://www.kaggle.com/aup

Kaggle may expose GPU accelerators (including T4 ×2 in some notebook configurations), but GPU availability does not grant permission to run a persistent Windows VM, remote desktop gateway, game streaming server or general-purpose cloud PC. Kaggle notebook sessions are also time-limited and their saved `/kaggle/working` output has a 20 GB limit; this is not durable block storage for a Windows system disk.

For this project, use an authorized Linux x86_64 VM provider that explicitly supports:
- Writable `/dev/kvm` and nested virtualization.
- QEMU/KVM, Secure-Boot OVMF, swtpm TPM 2.0 and Xvfb/PulseAudio.
- A persistent block volume for the Windows qcow2 disk, UEFI NVRAM and TPM state.
- A supported NVIDIA GPU/encoder if hardware video encoding is required.
- Public WebRTC connectivity or a configured TURN relay.

The host runtime checks for Kaggle environment markers and refuses to start there. This is intentional; do not bypass the guard or disguise the workload. The rest of the repository can run on a provider that permits this use.
