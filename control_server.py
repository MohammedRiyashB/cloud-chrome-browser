#!/usr/bin/env python3
import asyncio, hashlib, hmac, json, os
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
    peer=getattr(ws,"remote_address",None)
    if not authenticated(ws.request.headers):
        print(f"[websocket] Rejected unauthenticated connection from {peer}",flush=True)
        await ws.close(code=4401,reason="Login required")
        return
    print(f"[websocket] Authenticated client connected from {peer}",flush=True)
    w=int(os.environ.get("SCREEN_WIDTH","1366")); h=int(os.environ.get("SCREEN_HEIGHT","768"))
    cmd=["ffmpeg","-hide_banner","-loglevel","warning",
        "-thread_queue_size","512","-f","x11grab","-draw_mouse","1","-framerate","30","-video_size",f"{w}x{h}","-i",":0.0",
        "-thread_queue_size","512","-f","pulse","-i","cloudsink.monitor",
        "-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-profile:v","baseline","-level","3.1",
        "-pix_fmt","yuv420p","-r","30","-g","30","-keyint_min","30","-b:v",os.environ.get("VIDEO_BITRATE","3500k"),
        "-maxrate",os.environ.get("VIDEO_BITRATE","3500k"),"-bufsize","700k",
        "-c:a","aac","-b:a","128k","-ar","48000",
        "-movflags","+frag_keyframe+empty_moov+default_base_moof","-frag_duration","400000","-flush_packets","1",
        "-f","mp4","pipe:1"]
    try:
        proc=await asyncio.create_subprocess_exec(*cmd,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
    except Exception as exc:
        print(f"[ffmpeg] Failed to start: {exc!r}",flush=True)
        await ws.send(json.dumps({"type":"error","message":f"Could not start FFmpeg: {exc}"}))
        await ws.close(code=1011,reason="FFmpeg could not start")
        return
    print(f"[ffmpeg] Started pid={proc.pid}, display=:0, size={w}x{h}, audio=cloudsink.monitor",flush=True)

    async def video():
        try:
            while True:
                chunk=await proc.stdout.read(32768)
                if not chunk:
                    code=await proc.wait()
                    print(f"[ffmpeg] Encoder stopped with exit code {code}",flush=True)
                    try:
                        await ws.send(json.dumps({"type":"error","message":f"FFmpeg stopped (exit {code}); check PulseAudio/X11 logs."}))
                        await ws.close(code=1011,reason=f"FFmpeg exited ({code})")
                    except Exception: pass
                    break
                await ws.send(chunk)
        except Exception as exc:
            print(f"[websocket] Video sender stopped: {exc!r}",flush=True)

    async def ffmpeg_stderr():
        try:
            async for line in proc.stderr:
                print("[ffmpeg] "+line.decode("utf-8","replace").rstrip(),flush=True)
        except Exception as exc:
            print(f"[ffmpeg] stderr reader error: {exc!r}",flush=True)

    async def controls():
        try:
            async for msg in ws:
                if isinstance(msg,str): await handle_input(msg)
        except Exception as exc:
            print(f"[websocket] Control receiver stopped: {exc!r}",flush=True)

    try:
        await asyncio.gather(video(),controls(),ffmpeg_stderr())
    finally:
        if proc.returncode is None:
            proc.terminate()
            try: await asyncio.wait_for(proc.wait(),2)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
        print(f"[websocket] Client disconnected; ffmpeg return code={proc.returncode}",flush=True)

async def main():
    async with serve(handler,"127.0.0.1",9001,max_size=2**20,ping_interval=20,ping_timeout=20):
        print("[websocket] Media/input server listening on 127.0.0.1:9001",flush=True)
        await asyncio.Future()

if __name__=="__main__":
    if not PASSWORD: raise SystemExit("BROWSER_PASSWORD is required")
    asyncio.run(main())
