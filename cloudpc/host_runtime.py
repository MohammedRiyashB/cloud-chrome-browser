"""Authorized Linux VM runtime: Xvfb, PulseAudio, QEMU and WebRTC."""
from __future__ import annotations
import argparse,asyncio,os,shutil,signal,subprocess,sys,time
from cloudpc.config import HostConfig,validate_host_policy
from cloudpc.host_agent import main_async
from cloudpc.vm_host.diagnostics import inspect_host

def start_display(cfg):
 env=os.environ.copy();env["DISPLAY"]=cfg.display
 xvfb=shutil.which("Xvfb")
 if not xvfb:raise RuntimeError("Xvfb is required")
 proc=subprocess.Popen([xvfb,cfg.display,"-screen","0",f"{cfg.width}x{cfg.height}x24","-nolisten","tcp"],
  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 time.sleep(1)
 if proc.poll() is not None:raise RuntimeError("Xvfb failed to start")
 if shutil.which("pulseaudio"):
  subprocess.run(["pulseaudio","--start","--exit-idle-time=-1"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
  if shutil.which("pactl"):
   sinks=subprocess.run(["pactl","list","short","sinks"],env=env,capture_output=True,text=True,timeout=5).stdout
   if "cloudpc" not in sinks:
    subprocess.run(["pactl","load-module","module-null-sink","sink_name=cloudpc","rate=48000","channels=2"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8)
   subprocess.run(["pactl","set-default-sink","cloudpc"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
   env["CLOUDPC_AUDIO_MONITOR"]="cloudpc.monitor";os.environ["CLOUDPC_AUDIO_MONITOR"]="cloudpc.monitor"
 return proc,env

async def supervise(vm,control_plane,session_id,token,cfg):
 agent=asyncio.create_task(main_async(control_plane,session_id,token,cfg))
 try:
  while vm.poll() is None:await asyncio.sleep(.5)
 finally:
  agent.cancel()
  await asyncio.gather(agent,return_exceptions=True)

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--control-plane",required=True);parser.add_argument("--session-id",required=True);parser.add_argument("--iso")
 args=parser.parse_args()
 validate_host_policy();cfg=HostConfig.from_env()
 host=inspect_host();print("HOST DIAGNOSTICS:",host,flush=True)
 if not host.get("ready"):raise SystemExit("Host is not VM-ready: "+"; ".join(host.get("blockers",[])))
 token=os.getenv("CLOUDPC_HOST_TOKEN","")
 if not token:raise SystemExit("CLOUDPC_HOST_TOKEN is required")
 xvfb,env=start_display(cfg);vm=None
 try:
  vmargs=[sys.executable,"-m","cloudpc.vm_host.cli","start"]
  if args.iso:vmargs.extend(["--iso",args.iso])
  vm=subprocess.Popen(vmargs,env=env)
  asyncio.run(supervise(vm,args.control_plane,args.session_id,token,cfg))
 finally:
  if vm and vm.poll() is None:
   vm.send_signal(signal.SIGTERM)
   try:vm.wait(timeout=220)
   except subprocess.TimeoutExpired:vm.kill();vm.wait()
  xvfb.terminate()
  try:xvfb.wait(timeout=5)
  except subprocess.TimeoutExpired:xvfb.kill()
if __name__=="__main__":main()
