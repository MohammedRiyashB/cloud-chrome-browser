"""VM host CLI."""
from __future__ import annotations
import argparse,json
from cloudpc.config import HostConfig,validate_host_policy
from .diagnostics import inspect_host
from .qemu import run_vm
from .storage import VMStorage
def main():
    p=argparse.ArgumentParser(prog="cloudpc-vm");sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("doctor")
    start=sub.add_parser("start");start.add_argument("--iso",default=None,help="Windows ISO for first install; omit after install")
    sub.add_parser("checkpoint")
    a=p.parse_args();cfg=HostConfig.from_env()
    if a.cmd=="doctor":print(json.dumps(inspect_host(),indent=2))
    elif a.cmd=="start":
        validate_host_policy()
        raise SystemExit(run_vm(a.iso,data_dir=cfg.data_dir,persist_dir=cfg.persist_dir,memory_mb=cfg.memory_mb,cpus=cfg.cpus,disk_size_gb=cfg.disk_size_gb))
    else:print(json.dumps(VMStorage(cfg.data_dir,cfg.persist_dir).checkpoint(False),indent=2))
if __name__=="__main__":main()
