"""Authorized Linux host runtime: Xvfb, PulseAudio, Windows QEMU and WebRTC agent."""
from __future__ import annotations
import argparse,asyncio,os,shutil,signal,subprocess,sys,time
from pathlib import Path
from cloudpc.config import HostConfig,validate_host_policy
from cloudpc.host_agent import main_async
from cloudpc.vm_host.diagnostics import inspect_host
from cloudpc.vm_host.qemu import run_vm
def start_display(cfg):
 env=os.environ.copy();env["DISPLAY"]=cfg.display
 xvfb=shutil.which("Xvfb")
 if not xvfb:raise RuntimeError("Xvfb missing")
 p=subprocess.Popen([xvfb,cfg.display,"-screen","0",f"{cfg.width}x{cfg.height}x24","-nolisten","tcp"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 time.sleep(1)
 if p.poll() is not None:raise RuntimeError("Xvfb failed to start")
 if shutil.which("pulseaudio"):
  subprocess.run(["pulseaudio","--start","--exit-idle-time=-1"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8)
  if shutil.which("pactl"):
   subprocess.run(["pactl","load-module","module-null-sink","sink_name=cloudpc","rate=48000","channels=2"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8)\n   subprocess.run(["pactl","set-default-sink","cloudpc"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8)\n   env["CLOUDPC_AUDIO_MONITOR"]="cloudpc.monitor"
 return p,env
def main():
 p=argparse.ArgumentParser();p.add_argument("--control-plane",required=True);p.add_argument("--session-id",required=True);p.add_argument("--iso")
 a=p.parse_args();validate_host_policy();cfg=HostConfig.from_env()
 host=inspect_host()
 print("HOST DIAGNOSTICS:",host,flush=True)
 if not host.get("ready"):raise SystemExit("Host is not VM-ready: "+"; ".join(host.get("blockers",[])))
 token=os.getenv("CLOUDPC_HOST_TOKEN","")
 if not token:raise SystemExit("CLOUDPC_HOST_TOKEN is required")
 xvfb,env=start_display(cfg)
 try:
  vm=subprocess.Popen([sys.executable,"-m","cloudpc.vm_host.cli","start",*(["--iso",a.iso] if a.iso else [])],env=env)
  try:asyncio.run(main_async(a.control_plane,a.session_id,token,cfg))
  finally:
   if vm.poll() is None:
    vm.send_signal(signal.SIGTERM)
    try:vm.wait(timeout=220)
    except subprocess.TimeoutExpired:vm.kill();vm.wait()
 finally:
  xvfb.terminate()
  try:xvfb.wait(timeout=5)
  except subprocess.TimeoutExpired:xvfb.kill()
if __name__=="__main__":main()
