"""Build a guarded QEMU command for a Windows 11 UEFI/TPM guest."""
from __future__ import annotations
from pathlib import Path
import shutil

class VMHostError(RuntimeError): pass

def build_command(iso: str, disk: str, memory_mb: int = 8192, cpus: int = 4) -> list[str]:
    from .diagnostics import inspect_host
    host = inspect_host()
    if not host["ready"]:
        raise VMHostError("Host is not VM-ready: " + "; ".join(host["blockers"]))
    iso_path, disk_path = Path(iso), Path(disk)
    if not iso_path.is_file(): raise VMHostError("Windows ISO file not found")
    if memory_mb < 4096 or cpus < 2: raise VMHostError("Windows 11 VM needs at least 4096 MiB and 2 vCPUs")
    qemu = host["tools"]["qemu-system-x86_64"]
    return [qemu, "-name", "Windows11-CloudPC", "-machine", "q35,accel=kvm", "-cpu", "host", "-smp", str(cpus), "-m", str(memory_mb), "-drive", f"file={disk_path},if=virtio,format=qcow2", "-cdrom", str(iso_path), "-boot", "menu=on", "-device", "virtio-vga", "-device", "virtio-net-pci,netdev=n1", "-netdev", "user,id=n1", "-device", "qemu-xhci", "-device", "usb-tablet", "-device", "usb-kbd", "-display", "none", "-vnc", "127.0.0.1:1", "-qmp", "unix:/tmp/cloudpc-qmp.sock,server=on,wait=off"]
