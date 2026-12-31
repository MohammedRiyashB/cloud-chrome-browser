"""Low-overhead desktop capture and non-blocking PulseAudio loopback tracks."""
from __future__ import annotations
import asyncio,shutil,subprocess,time
from fractions import Fraction
import av,mss,numpy as np
from aiortc import MediaStreamTrack
from aiortc.mediastreams import MediaStreamError

class DesktopVideoTrack(MediaStreamTrack):
 kind="video"
 def __init__(self,width=1920,height=1080,fps=60,monitor=1):
  super().__init__();self.width=width;self.height=height;self.fps=max(15,min(60,fps))
  self.monitor=monitor;self.started=time.monotonic();self.frames=0;self.last_capture_ms=0
  self.clock=0;self.step=90000//self.fps
 def _grab(self):
  with mss.mss() as sct:
   monitors=sct.monitors;target=monitors[self.monitor] if self.monitor<len(monitors) else monitors[0]
   raw=np.asarray(sct.grab(target))
  h,w=raw.shape[:2]
  if (w,h)!=(self.width,self.height):
   ys=(np.arange(self.height)*h/self.height).astype(np.int32)
   xs=(np.arange(self.width)*w/self.width).astype(np.int32)
   raw=raw[ys[:,None],xs[None,:]]
  return raw
 async def recv(self):
  if self.readyState!="live":raise MediaStreamError
  started=time.monotonic()
  try:raw=await asyncio.to_thread(self._grab)
  except Exception as exc:raise MediaStreamError from exc
  frame=av.VideoFrame.from_ndarray(raw,format="bgra")
  frame.pts=self.clock;frame.time_base=Fraction(1,90000);self.clock+=self.step
  self.frames+=1;self.last_capture_ms=(time.monotonic()-started)*1000
  delay=1/self.fps-(time.monotonic()-started)
  if delay>0:await asyncio.sleep(delay)
  return frame

class PulseAudioTrack(MediaStreamTrack):
 """48 kHz stereo audio loopback. Missing audio devices produce silence, not a hung track."""
 kind="audio"
 def __init__(self,device="cloudpc.monitor",sample_rate=48000,channels=2):
  super().__init__();self.device=device;self.sample_rate=sample_rate;self.channels=channels
  self.proc=None;self.pts=0;self.available=False;self._start_lock=asyncio.Lock()
 async def _start(self):
  if self.proc:return
  async with self._start_lock:
   if self.proc:return
   exe=shutil.which("parec")
   if not exe:return
   try:
    self.proc=await asyncio.create_subprocess_exec(exe,"--raw","--format=s16le",f"--rate={self.sample_rate}",
     f"--channels={self.channels}",f"--device={self.device}",stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
    await asyncio.sleep(.05)
    self.available=self.proc.returncode is None
   except OSError:self.proc=None;self.available=False
 async def recv(self):
  if self.readyState!="live":raise MediaStreamError
  await self._start();needed=960*self.channels*2;data=bytes(needed)
  if self.proc and self.proc.stdout:
   try:data=await asyncio.wait_for(self.proc.stdout.readexactly(needed),timeout=.25);self.available=True
   except (asyncio.TimeoutError,asyncio.IncompleteReadError):
    self.available=False
    if self.proc.returncode is not None:self.proc=None
  frame=av.AudioFrame(format="s16",layout="stereo",samples=960)
  frame.planes[0].update(data);frame.sample_rate=self.sample_rate
  frame.pts=self.pts;frame.time_base=Fraction(1,self.sample_rate);self.pts+=960
  return frame
 def stop(self):
  super().stop()
  if self.proc and self.proc.returncode is None:self.proc.terminate()

def probe_nvenc()->dict:
 """Hardware capability probe only. aiortc's active H.264 encoder is not NVENC-wired yet."""
 ffmpeg=shutil.which("ffmpeg")
 if not ffmpeg:return {"available":False,"encoder":"software","reason":"ffmpeg_missing"}
 try:
  p=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-f","lavfi","-i",
   "color=c=black:s=1280x720:r=30","-frames:v","2","-c:v","h264_nvenc","-f","null","-"],
   capture_output=True,text=True,timeout=12)
  return {"available":p.returncode==0,"encoder":"h264_nvenc_available" if p.returncode==0 else "software",
   "reason":"probe_passed" if p.returncode==0 else (p.stderr[-300:] or "probe_failed")}
 except (OSError,subprocess.SubprocessError) as exc:return {"available":False,"encoder":"software","reason":str(exc)}
