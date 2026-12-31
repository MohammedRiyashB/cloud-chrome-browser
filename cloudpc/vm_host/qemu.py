"""Windows 11 QEMU command builder with UEFI Secure Boot and TPM 2.0."""
from __future__ import annotations
import os,shutil,signal,subprocess,time
from pathlib import Path
from .diagnostics import inspect_host
from .storage import VMStorage
from .qmp import QMPClient,QMPError
class VMHostError(RuntimeError):pass

def build_command(iso:str|None,disk:str,memory_mb=8192,cpus=4,*,code_firmware=None,vars_file=None,
                  tpm_socket=None,qmp_socket="/tmp/cloudpc-qmp.sock",display="sdl,gl=off"):
    host=inspect_host()
    if not host["ready"]:raise VMHostError("Host is not VM-ready: "+"; ".join(host["blockers"]))
    iso_path=Path(iso).expanduser() if iso else None
    disk_path=Path(disk).expanduser()
    if iso_path and not iso_path.is_file():raise VMHostError("Windows installation ISO not found")
    if memory_mb<4096 or cpus<2:raise VMHostError("Windows 11 needs at least 4096 MiB RAM and 2 vCPUs")
    fw=host["firmware"];code=Path(code_firmware or fw["code"]);vars=Path(vars_file or fw["vars"])
    if not code.is_file() or not vars.is_file():raise VMHostError("Secure Boot OVMF firmware files missing")
    if not tpm_socket:raise VMHostError("Running swtpm TPM 2.0 socket is required")
    disk_path.parent.mkdir(parents=True,exist_ok=True)
    args=[host["tools"]["qemu-system-x86_64"],"-name","Windows11-CloudPC",
      "-machine","q35,smm=on,accel=kvm","-cpu","host,hv-relaxed,hv-vapic,hv-spinlocks=0x1fff",
      "-smp",str(cpus),"-m",str(memory_mb),
      "-drive",f"if=pflash,unit=0,format=raw,readonly=on,file={code}",
      "-drive",f"if=pflash,unit=1,format=raw,file={vars}",
      "-global","driver=cfi.pflash01,property=secure,value=on",
      "-chardev",f"socket,id=chrtpm,path={tpm_socket}",
      "-tpmdev","emulator,id=tpm0,chardev=chrtpm","-device","tpm-tis,tpmdev=tpm0",
      "-drive",f"if=none,id=osdisk,format=qcow2,file={disk_path}",
      "-device","ich9-ahci,id=sata","-device","ide-hd,drive=osdisk,bus=sata.0",
      "-vga","std","-full-screen","-device","e1000e,netdev=net0","-netdev","user,id=net0",
      "-device","qemu-xhci","-device","usb-tablet","-device","usb-kbd",
      "-audiodev","pa,id=cloudpc-audio","-device","ich9-intel-hda","-device","hda-output,audiodev=cloudpc-audio",
      "-display",display,"-qmp",f"unix:{qmp_socket},server=on,wait=off"]
    if iso_path:
        args += ["-drive",f"file={iso_path},media=cdrom,if=none,id=install","-device","ide-cd,drive=install,bus=sata.1","-boot","menu=on,order=dc"]
    else:args += ["-boot","menu=on,order=c"]
    return args

def start_swtpm(tpm_dir:Path,socket_path:Path):
    exe=shutil.which("swtpm")
    if not exe:raise VMHostError("swtpm not installed")
    tpm_dir.mkdir(parents=True,exist_ok=True);socket_path.parent.mkdir(parents=True,exist_ok=True)
    if socket_path.exists():socket_path.unlink()
    return subprocess.Popen([exe,"socket","--tpm2","--tpmstate",f"dir={tpm_dir}",
      "--ctrl",f"type=unixio,path={socket_path}","--log","level=20"],
      stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)

def graceful_shutdown(process,qmp_socket:Path,timeout:int)->bool:
    if process.poll() is not None:return False
    qmp=QMPClient(qmp_socket,timeout=3)
    try:
        try:qmp.execute("system_powerdown")
        except (OSError,QMPError):return False
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline and process.poll() is None:
            try:state=qmp.execute("query-status").get("status")
            except (OSError,QMPError):state=None
            if state=="shutdown":
                try:qmp.execute("quit")
                except (OSError,QMPError):pass
                try:process.wait(timeout=15);return True
                except subprocess.TimeoutExpired:return False
            time.sleep(1)
        try:qmp.execute("quit")
        except (OSError,QMPError):pass
        try:process.wait(timeout=15)
        except subprocess.TimeoutExpired:pass
        return False
    finally:qmp.close()

def run_vm(iso:str|None,*,data_dir:Path,persist_dir:Path|None=None,memory_mb=8192,cpus=4,disk_size_gb=96,display="sdl,gl=off"):
    host=inspect_host()
    if not host["ready"]:raise VMHostError("Host is not VM-ready: "+"; ".join(host["blockers"]))
    available=host.get("available_memory_mb",host.get("memory_mb",0))
    if available and memory_mb+2048>available:raise VMHostError(f"VM RAM plus host reserve exceeds available RAM ({available} MiB)")
    data_dir.mkdir(parents=True,exist_ok=True)
    store=VMStorage(data_dir,persist_dir);store.prepare()
    disk=data_dir/"windows11.qcow2";vars_file=data_dir/"OVMF_VARS.fd";tpm_dir=data_dir/"tpm"
    if not disk.exists():
        subprocess.run([host["tools"]["qemu-img"],"create","-f","qcow2",str(disk),f"{disk_size_gb}G"],check=True,timeout=120)
    if not vars_file.exists():shutil.copy2(host["firmware"]["vars"],vars_file)
    qmp_socket=Path(os.getenv("CLOUDPC_QMP_SOCKET",str(data_dir/"qmp.sock")))
    tpm_socket=Path(os.getenv("CLOUDPC_TPM_SOCKET",str(tpm_dir/"swtpm.sock")))
    qmp_socket.parent.mkdir(parents=True,exist_ok=True);tpm_socket.parent.mkdir(parents=True,exist_ok=True)
    for p in (qmp_socket,tpm_socket):
        if p.exists():p.unlink()
    tpm=start_swtpm(tpm_dir,tpm_socket);proc=None;safe_checkpoint=False
    shutdown_timeout=max(45,int(os.getenv("CLOUDPC_QEMU_SHUTDOWN_TIMEOUT","180")));old_handler=None
    try:
        deadline=time.monotonic()+8
        while not tpm_socket.exists() and time.monotonic()<deadline:
            if tpm.poll() is not None:raise VMHostError("swtpm exited before socket creation")
            time.sleep(.1)
        if not tpm_socket.exists():raise VMHostError("Timed out waiting for TPM socket")
        cmd=build_command(iso,str(disk),memory_mb,cpus,code_firmware=host["firmware"]["code"],
             vars_file=str(vars_file),tpm_socket=str(tpm_socket),qmp_socket=str(qmp_socket),display=display)
        env=os.environ.copy();env.setdefault("DISPLAY",":99")
        proc=subprocess.Popen(cmd,env=env)
        print(f"Windows VM process started (pid={proc.pid})",flush=True)
        def on_term(*_):
            nonlocal safe_checkpoint
            if proc and proc.poll() is None:
                safe_checkpoint=graceful_shutdown(proc,qmp_socket,shutdown_timeout)
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:safe_checkpoint=False;proc.kill();proc.wait()
        old_handler=signal.signal(signal.SIGTERM,on_term)
        try:return proc.wait()
        except KeyboardInterrupt:
            safe_checkpoint=graceful_shutdown(proc,qmp_socket,shutdown_timeout)
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=20)
                except subprocess.TimeoutExpired:safe_checkpoint=False;proc.kill();proc.wait()
            return proc.returncode or 0
    finally:
        if old_handler is not None:signal.signal(signal.SIGTERM,old_handler)
        if proc and proc.poll() is None:
            safe_checkpoint=graceful_shutdown(proc,qmp_socket,shutdown_timeout)
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=20)
                except subprocess.TimeoutExpired:safe_checkpoint=False;proc.kill();proc.wait()
        if tpm.poll() is None:
            tpm.terminate()
            try:tpm.wait(timeout=5)
            except subprocess.TimeoutExpired:tpm.kill()
        if persist_dir and safe_checkpoint:
            store.checkpoint(False)
        elif persist_dir:
            print("Guest shutdown not confirmed; skipping checkpoint to protect previous generation.",flush=True)
