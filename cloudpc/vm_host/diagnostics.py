"""Fail-closed diagnostics for an accelerated Windows 11 VM host."""
from __future__ import annotations
import os,re,shutil,subprocess
from pathlib import Path
from typing import Any
FIRMWARE_PAIRS=(
("/usr/share/OVMF/OVMF_CODE_4M.secboot.fd","/usr/share/OVMF/OVMF_VARS_4M.ms.fd"),
("/usr/share/OVMF/OVMF_CODE_4M.secboot.fd","/usr/share/OVMF/OVMF_VARS_4M.secboot.fd"),
("/usr/share/edk2/ovmf/OVMF_CODE.secboot.fd","/usr/share/edk2/ovmf/OVMF_VARS.secboot.fd"),
("/usr/share/edk2-ovmf/x64/OVMF_CODE.secboot.fd","/usr/share/edk2-ovmf/x64/OVMF_VARS.secboot.fd"))
TOOLS=("qemu-system-x86_64","qemu-img","swtpm","Xvfb","xdotool")
def run(cmd,timeout=5):
    try:return subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,check=False)
    except (OSError,subprocess.SubprocessError):return None
def memory():
    values={}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith(("MemTotal:","MemAvailable:")):
                k,v=line.split(":",1);values[k]=int(v.strip().split()[0])*1024
    except (OSError,ValueError,IndexError):pass
    return values.get("MemTotal",0),values.get("MemAvailable",0)
def gpu():
    smi,ffmpeg=shutil.which("nvidia-smi"),shutil.which("ffmpeg")
    g=run([smi,"--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu","--format=csv,noheader,nounits"],4) if smi else None
    e=run([ffmpeg,"-hide_banner","-encoders"],8) if ffmpeg else None
    return {"available":bool(g and g.returncode==0 and g.stdout.strip()),
            "name":g.stdout.strip().splitlines()[0].split(",")[0].strip() if g and g.stdout.strip() else None,
            "nvenc":bool(e and e.returncode==0 and "h264_nvenc" in e.stdout+e.stderr)}
def inspect_host()->dict[str,Any]:
    blockers=[];kvm=Path("/dev/kvm");kvm_ok=kvm.exists() and os.access(kvm,os.R_OK|os.W_OK)
    tools={x:shutil.which(x) for x in TOOLS}
    blockers.extend(f"missing executable: {x}" for x,p in tools.items() if not p)
    backends=[]
    if tools["qemu-system-x86_64"]:
        result=run([tools["qemu-system-x86_64"],"-display","help"])
        if result is None:blockers.append("cannot inspect QEMU display backends")
        else:
            backends=re.findall(r"(?m)^\s*([a-z0-9_-]+)\s*$",(result.stdout+"\n"+result.stderr).lower())
            if "sdl" not in backends:blockers.append("QEMU SDL backend missing; install qemu-system-gui")
    firmware=next(({"code":c,"vars":v} for c,v in FIRMWARE_PAIRS if Path(c).is_file() and Path(v).is_file()),None)
    if not kvm_ok:blockers.append("/dev/kvm absent or not readable/writable")
    if not firmware:blockers.append("Secure-Boot OVMF CODE/VARS pair not found")
    total,available=memory()
    return {"ready":not blockers,"kvm_device_present":kvm.exists(),"kvm_read_write":kvm_ok,
        "tools":tools,"display_backends":backends,"firmware":firmware,"cpu_count":os.cpu_count(),
        "memory_mb":round(total/1048576),"available_memory_mb":round(available/1048576),
        "gpu":gpu(),"blockers":blockers}
if __name__=="__main__":
    import json
    print(json.dumps(inspect_host(),indent=2))
