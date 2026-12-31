"""Generation-based VM disk, UEFI NVRAM and TPM checkpoints."""
from __future__ import annotations
import json,os,shutil,subprocess,time,uuid
from pathlib import Path
class StorageError(RuntimeError):pass
def copy_file(src:Path,dst:Path):
    dst.parent.mkdir(parents=True,exist_ok=True)
    cp=shutil.which("cp")
    if cp:
        r=subprocess.run([cp,"--sparse=always","--reflink=auto",str(src),str(dst)],capture_output=True,check=False)
        if r.returncode==0:return
        dst.unlink(missing_ok=True)
    shutil.copy2(src,dst)
class VMStorage:
    FILES=("windows11.qcow2","OVMF_VARS.fd")
    def __init__(self,work_dir:Path,persist_dir:Path|None=None):
        self.work=work_dir.expanduser();self.persist=persist_dir.expanduser() if persist_dir else None
    def complete(self,p:Path)->bool:
        try:
            m=json.loads((p/"manifest.json").read_text())
            if m.get("format")!=2:return False
            for name in self.FILES:
                f=p/name
                if not f.is_file() or f.stat().st_size!=m.get("files",{}).get(name):return False
            t=p/"tpm"
            return t.is_dir() and any(x.is_file() and not x.name.endswith(".sock") for x in t.rglob("*"))
        except (OSError,ValueError,TypeError):return False
    def active(self):
        if not self.persist:return None
        pointer=self.persist/"CURRENT";snapshots=self.persist/"snapshots"
        if pointer.is_file():
            name=pointer.read_text().strip()
            if not name or Path(name).name!=name:raise StorageError("invalid CURRENT snapshot pointer")
            path=snapshots/name
            if not self.complete(path):raise StorageError("CURRENT references incomplete snapshot; refusing restore")
            return path
        candidates=sorted((p for p in snapshots.iterdir() if p.is_dir() and p.name.startswith("snapshot-")),
                          key=lambda p:p.stat().st_mtime,reverse=True) if snapshots.is_dir() else []
        return next((p for p in candidates if self.complete(p)),None)
    def prepare(self):
        self.work.mkdir(parents=True,exist_ok=True)
        if self.persist:
            self.persist.mkdir(parents=True,exist_ok=True)
            snap=self.active()
            if snap:
                for n in self.FILES:copy_file(snap/n,self.work/n)
                t=self.work/"tpm"
                if t.exists():shutil.rmtree(t)
                shutil.copytree(snap/"tpm",t,ignore=shutil.ignore_patterns("*.sock"))
        (self.work/"tpm").mkdir(exist_ok=True)
        return {"persistent":bool(self.persist),"work_dir":str(self.work)}
    @staticmethod
    def fsync(path:Path):
        with path.open("rb+") as f:f.flush();os.fsync(f.fileno())
    def checkpoint(self,vm_running=False):
        if vm_running:raise StorageError("cannot checkpoint a running VM")
        if not self.persist:raise StorageError("CLOUDPC_PERSIST_DIR not set; VM disk is ephemeral")
        for n in self.FILES:
            if not (self.work/n).is_file():raise StorageError(f"missing {n}")
        tpm=self.work/"tpm"
        if not tpm.is_dir() or not any(p.is_file() and not p.name.endswith(".sock") for p in tpm.rglob("*")):
            raise StorageError("TPM state is empty")
        snaps=self.persist/"snapshots";snaps.mkdir(parents=True,exist_ok=True)
        gen=f"snapshot-{int(time.time())}-{uuid.uuid4().hex[:12]}"
        stage=snaps/(".stage-"+gen);final=snaps/gen;stage.mkdir()
        try:
            for n in self.FILES:copy_file(self.work/n,stage/n)
            shutil.copytree(tpm,stage/"tpm",ignore=shutil.ignore_patterns("*.sock"))
            manifest={"format":2,"generation":gen,"saved_at_unix":int(time.time()),
                      "files":{n:(stage/n).stat().st_size for n in self.FILES}}
            (stage/"manifest.json").write_text(json.dumps(manifest,indent=2))
            for f in (p for p in stage.rglob("*") if p.is_file()):self.fsync(f)
            os.replace(stage,final)
            tmp=self.persist/("CURRENT."+uuid.uuid4().hex+".tmp")
            with tmp.open("w") as f:f.write(gen+"\n");f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.persist/"CURRENT")
            generations=sorted((p for p in snaps.iterdir() if p.is_dir() and p.name.startswith("snapshot-")),
                key=lambda p:p.stat().st_mtime,reverse=True)
            for stale in generations[3:]:
                if stale.name!=gen:shutil.rmtree(stale,ignore_errors=True)
            return {"ok":True,"generation":gen,"saved_at_unix":manifest["saved_at_unix"]}
        finally:shutil.rmtree(stage,ignore_errors=True)
