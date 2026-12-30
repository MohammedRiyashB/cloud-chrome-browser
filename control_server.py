#!/usr/bin/env python3
import asyncio, hashlib, hmac, json, os, shlex
from http.cookies import SimpleCookie
import websockets
from websockets.asyncio.server import serve
USER=os.environ.get("BROWSER_USER","browser")
PASSWORD=os.environ.get("BROWSER_PASSWORD","")
COOKIE="cloud_chrome_session"
def token():
 return hmac.new(PASSWORD.encode(),("cloud-chrome-session:"+USER).encode(),hashlib.sha256).hexdigest()
def authenticated(headers):
 jar=SimpleCookie()
 try: jar.load(headers.get("Cookie",""))
 except Exception: return False
 item=jar.get(COOKIE)
 return bool(item and PASSWORD and hmac.compare_digest(item.value,token()))
async def run(*args):
 try:
  p=await asyncio.create_subprocess_exec(*args,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
  await asyncio.wait_for(p.wait(),1.5)
 except Exception: pass
async def handle_input(msg):
 try: d=json.loads(msg)
 except Exception: return
 t=d.get("type")
 if t=="move":
  x=max(0,min(int(d.get("x",0)),4096)); y=max(0,min(int(d.get("y",0)),2160))
  await run("xdotool","mousemove",str(x),str(y))
 elif t in ("down","up"):
  key=str(d.get("key",""))[:24]
  if key.replace("_","").isalnum():
   await run("xdotool","keydown" if t=="down" else "keyup",key)
 elif t=="click":
  b=max(1,min(int(d.get("button",1)),3))
  await run("xdotool","click",str(b))
 elif t=="wheel":
  b=4 if int(d.get("delta",0))<0 else 5
  await run("xdotool","click",str(b))
 elif t=="text":
  s=str(d.get("value",""))[:120]
  await run("xdotool","type","--clearmodifiers","--delay","1",s)
async def handler(ws):
 if not authenticated(ws.request.headers):
  await ws.close(code=4401,reason="Login required"); return
 w=int(os.environ.get("SCREEN_WIDTH","1366")); h=int(os.environ.get("SCREEN_HEIGHT","768"))
 cmd=["ffmpeg","-hide_banner","-loglevel","error",
  "-thread_queue_size","512","-f","x11grab","-draw_mouse","1","-framerate","30","-video_size",f"{w}x{h}","-i",":0.0",
  "-thread_queue_size","512","-f","pulse","-i","cloudsink.monitor",
  "-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-profile:v","baseline","-level","3.1",
  "-pix_fmt","yuv420p","-r","30","-g","30","-keyint_min","30","-b:v",os.environ.get("VIDEO_BITRATE","3500k"),
  "-maxrate",os.environ.get("VIDEO_BITRATE","3500k"),"-bufsize","700k",
  "-c:a","aac","-b:a","128k","-ar","48000",
  "-movflags","+frag_keyframe+empty_moov+default_base_moof","-frag_duration","400000","-flush_packets","1",
  "-f","mp4","pipe:1"]
 proc=await asyncio.create_subprocess_exec(*cmd,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
 async def video():
  while True:
   chunk=await proc.stdout.read(32768)
   if not chunk: break
   await ws.send(chunk)
 async def controls():
  async for msg in ws:
   if isinstance(msg,str): await handle_input(msg)
 try:
  await asyncio.gather(video(),controls())
 finally:
  if proc.returncode is None:
   proc.terminate()
   try: await asyncio.wait_for(proc.wait(),2)
   except asyncio.TimeoutError: proc.kill()
async def main():
 async with serve(handler,"127.0.0.1",9001,max_size=2**20,ping_interval=20,ping_timeout=20):
  print("WebSocket media/input server listening on 9001",flush=True)
  await asyncio.Future()
if __name__=="__main__":
 if not PASSWORD: raise SystemExit("BROWSER_PASSWORD is required")
 asyncio.run(main())
