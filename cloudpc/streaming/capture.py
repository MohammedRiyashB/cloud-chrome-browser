"""Low-overhead desktop capture and audio loopback tracks for aiortc."""
from __future__ import annotations
import asyncio,subprocess,time
from fractions import Fraction
from typing import Optional
import av
import mss
import numpy as np
from aiortc import MediaStreamTrack
from aiortc.mediastreams import MediaStreamError

class DesktopVideoTrack(MediaStreamTrack):
    kind="video"
    def __init__(self,width=1920,height=1080,fps=60,monitor=1):
        super().__init__();self.width=width;self.height=height;self.fps=max(15,min(60,fps))
        self.monitor=monitor;self.started=time.monotonic();self.frames=0;self.last_capture_ms=0
        self._clock=0;self._step=90000//self.fps
    def _grab(self):
        with mss.mss() as sct:
            mons=sct.monitors
            target=mons[self.monitor] if self.monitor<len(mons) else mons[0]
            raw=np.asarray(sct.grab(target))
        h,w=raw.shape[:2]
        if (w,h)!=(self.width,self.height):
            # Resize only if the Xvfb display doesn't match the requested stream size.
            raw=cv2_resize(raw,self.width,self.height)
        return raw
    async def recv(self):
        if self.readyState!="live":raise MediaStreamError
        started=time.monotonic()
        try:raw=await asyncio.to_thread(self._grab)
        except Exception as exc:raise MediaStreamError from exc
        frame=av.VideoFrame.from_ndarray(raw,format="bgra")
        frame.pts=self._clock;frame.time_base=Fraction(1,90000);self._clock+=self._step
        self.frames+=1;self.last_capture_ms=(time.monotonic()-started)*1000
        delay=1/self.fps-(time.monotonic()-started)
        if delay>0:await asyncio.sleep(delay)
        return frame

def cv2_resize(raw,width,height):
    # Dependency-free nearest-neighbour fallback; normal operation uses exact Xvfb dimensions.
    ys=(np.arange(height)*raw.shape[0]/height).astype(np.int32)
    xs=(np.arange(width)*raw.shape[1]/width).astype(np.int32)
    return raw[ys[:,None],xs[None,:]]

class PulseAudioTrack(MediaStreamTrack):
    """48 kHz stereo loopback from a PulseAudio null-sink monitor."""
    kind="audio"
    def __init__(self,device="cloudpc.monitor",sample_rate=48000,channels=2):
        super().__init__();self.device=device;self.sample_rate=sample_rate;self.channels=channels
        self.proc=None;self.pts=0;self._buffer=bytearray();self.available=False
    def _start(self):
        if self.proc:return
        import shutil
        exe=shutil.which("parec")
        if not exe:return
        try:
            self.proc=subprocess.Popen([exe,"--raw",f"--format=s16le",f"--rate={self.sample_rate}",
              f"--channels={self.channels}",f"--device={self.device}"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
            self.available=True
        except OSError:self.proc=None
    def _read_chunk(self):
        self._start()
        needed=960*self.channels*2
        if not self.proc or not self.proc.stdout:return bytes(needed)
        while len(self._buffer)<needed:
            data=self.proc.stdout.read(needed-len(self._buffer))
            if not data:
                self.available=False;return bytes(needed)
            self._buffer.extend(data)
        out=bytes(self._buffer[:needed]);del self._buffer[:needed];return out
    async def recv(self):
        if self.readyState!="live":raise MediaStreamError
        data=await asyncio.to_thread(self._read_chunk)
        frame=av.AudioFrame(format="s16",layout="stereo",samples=960)
        frame.planes[0].update(data);frame.sample_rate=self.sample_rate
        frame.pts=self.pts;frame.time_base=Fraction(1,self.sample_rate);self.pts+=960
        return frame
    def stop(self):
        super().stop()
        if self.proc:
            self.proc.terminate()
            try:self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:self.proc.kill()
            self.proc=None

def probe_nvenc()->dict:
    """Capability probe only; aiortc's built-in encoder remains the active encoder."""
    import shutil
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:return {"available":False,"encoder":"software","reason":"ffmpeg_missing"}
    try:
        p=subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-f","lavfi","-i",
          "color=c=black:s=1280x720:r=30","-frames:v","2","-c:v","h264_nvenc","-f","null","-"],
          capture_output=True,text=True,timeout=12)
        return {"available":p.returncode==0,"encoder":"h264_nvenc" if p.returncode==0 else "software",
          "reason":"probe_passed" if p.returncode==0 else (p.stderr[-300:] or "probe_failed")}
    except (OSError,subprocess.SubprocessError) as exc:return {"available":False,"encoder":"software","reason":str(exc)}
