"""Fail-closed capability checks for a Windows VM host."""
from __future__ import annotations
import json, shutil
from pathlib import Path

REQUIRED_TOOLS = ("qemu-system-x86_64", "qemu-img", "swtpm")
FIRMWARE_CANDIDATES = (
    "/usr/share/OVMF/OVMF_CODE.fd",
    "/usr/share/edk2/x64/OVMF_CODE.fd",
    "/usr/share/OVMF/OVMF_CODE_4M.fd",
)

def inspect_host() -> dict:
    kvm = Path("/dev/kvm")
    tools = {name: shutil.which(name) for name in REQUIRED_TOOLS}
    firmware = next((p for p in FIRMWARE_CANDIDATES if Path(p).is_file()), None)
    result = {
        "kvm_device_present": kvm.exists(),
        "kvm_read_write": kvm.exists() and __import__("os").access(kvm, __import__("os").R_OK | __import__("os").W_OK),
        "tools": tools,
        "ovmf_code": firmware,
        "ready": bool(kvm.exists() and __import__("os").access(kvm, __import__("os").R_OK | __import__("os").W_OK) and all(tools.values()) and firmware),
    }
    result["blockers"] = (["/dev/kvm unavailable or not readable/writable"] if not result["kvm_read_write"] else [])
    result["blockers"] += [f"missing executable: {name}" for name, path in tools.items() if not path]
    if not firmware: result["blockers"].append("OVMF UEFI firmware not found")
    return result

if __name__ == "__main__":
    print(json.dumps(inspect_host(), indent=2))
