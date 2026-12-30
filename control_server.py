#!/usr/bin/env python3
import asyncio
import hashlib
import hmac
import json
import os
from http.cookies import SimpleCookie

from websockets.asyncio.server import serve

USER = os.environ.get("BROWSER_USER", "browser")
PASSWORD = os.environ.get("BROWSER_PASSWORD", "")
COOKIE = "cloud_chrome_session"


def token():
    return hmac.new(
        PASSWORD.encode(),
        ("cloud-chrome-session:" + USER).encode(),
        hashlib.sha256,
    ).hexdigest()


def authenticated(headers):
    jar = SimpleCookie()
    try:
        jar.load(headers.get("Cookie", ""))
    except Exception:
        return False
    item = jar.get(COOKIE)
    return bool(item and PASSWORD and hmac.compare_digest(item.value, token()))


async def run(*args):
    try:
        p = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await asyncio.wait_for(p.wait(), 1.5)
    except Exception:
        pass


async def handle_input(msg):
    try:
        data = json.loads(msg)
    except Exception:
        return

    event_type = data.get("type")
    if event_type == "move":
        x = max(0, min(int(data.get("x", 0)), 4096))
        y = max(0, min(int(data.get("y", 0)), 2160))
        await run("xdotool", "mousemove", str(x), str(y))
    elif event_type in ("down", "up"):
        key = str(data.get("key", ""))[:24]
        if key.replace("_", "").isalnum():
            await run("xdotool", "keydown" if event_type == "down" else "keyup", key)
    elif event_type == "click":
        button = max(1, min(int(data.get("button", 1)), 3))
        await run("xdotool", "click", str(button))
    elif event_type == "wheel":
        button = 4 if int(data.get("delta", 0)) < 0 else 5
        await run("xdotool", "click", str(button))
    elif event_type == "text":
        value = str(data.get("value", ""))[:120]
        await run("xdotool", "type", "--clearmodifiers", "--delay", "1", value)


async def handler(ws):
    peer = getattr(ws, "remote_address", None)
    if not authenticated(ws.request.headers):
        print(f"[websocket] Rejected unauthenticated connection from {peer}", flush=True)
        await ws.close(code=4401, reason="Login required")
        return

    print(f"[websocket] Authenticated client connected from {peer}", flush=True)

    source_width = int(os.environ.get("SCREEN_WIDTH", "1366"))
    source_height = int(os.environ.get("SCREEN_HEIGHT", "768"))
    video_width = int(os.environ.get("VIDEO_WIDTH", "1280"))
    video_height = int(os.environ.get("VIDEO_HEIGHT", "720"))

    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "warning",
        "-thread_queue_size", "512",
        "-f", "x11grab", "-draw_mouse", "1", "-framerate", "30",
        "-video_size", f"{source_width}x{source_height}", "-i", ":0.0",
        "-thread_queue_size", "512",
        "-f", "pulse", "-i", "cloudsink.monitor",
        "-vf", f"scale={video_width}:{video_height}:flags=fast_bilinear",
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
        "-profile:v", "baseline", "-level:v", "3.1",
        "-pix_fmt", "yuv420p", "-r", "30",
        "-g", "30", "-keyint_min", "30",
        "-b:v", os.environ.get("VIDEO_BITRATE", "2500k"),
        "-maxrate", os.environ.get("VIDEO_BITRATE", "2500k"),
        "-bufsize", "500k",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-movflags", "+frag_keyframe+empty_moov+default_base_moof",
        "-frag_duration", "400000", "-flush_packets", "1",
        "-f", "mp4", "pipe:1",
    ]

    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except Exception as exc:
        print(f"[ffmpeg] Failed to start: {exc!r}", flush=True)
        try:
            await ws.send(json.dumps({
                "type": "error",
                "message": f"Could not start FFmpeg: {exc}",
            }))
            await ws.close(code=1011, reason="FFmpeg could not start")
        except Exception:
            pass
        return

    print(
        f"[ffmpeg] Started pid={process.pid}, capture={source_width}x{source_height}, "
        f"encode={video_width}x{video_height}@30, audio=cloudsink.monitor",
        flush=True,
    )

    async def send_video():
        sent_bytes = 0
        loop = asyncio.get_running_loop()
        last_report = loop.time()

        while True:
            chunk = await process.stdout.read(32768)
            if not chunk:
                exit_code = await process.wait()
                print(f"[ffmpeg] Encoder stopped with exit code {exit_code}", flush=True)
                try:
                    await ws.send(json.dumps({
                        "type": "error",
                        "message": f"FFmpeg stopped (exit {exit_code}); inspect server logs.",
                    }))
                    await ws.close(code=1011, reason=f"FFmpeg exited ({exit_code})")
                except Exception:
                    pass
                return

            await ws.send(chunk)
            sent_bytes += len(chunk)

            now = loop.time()
            if now - last_report >= 5:
                print(f"[stream] Sent {sent_bytes} bytes in the last reporting window", flush=True)
                sent_bytes = 0
                last_report = now

    async def read_ffmpeg_errors():
        async for line in process.stderr:
            message = line.decode("utf-8", "replace").rstrip()
            if message:
                print("[ffmpeg] " + message, flush=True)

    async def receive_controls():
        try:
            async for message in ws:
                if isinstance(message, str):
                    await handle_input(message)
        except Exception as exc:
            print(f"[websocket] Control receiver stopped: {exc!r}", flush=True)

    tasks = [
        asyncio.create_task(send_video(), name="video-sender"),
        asyncio.create_task(read_ffmpeg_errors(), name="ffmpeg-stderr"),
        asyncio.create_task(receive_controls(), name="control-receiver"),
    ]

    try:
        # A closed TV socket must stop FFmpeg immediately. Waiting for every
        # task here would leave the video task blocked on stdout indefinitely.
        done, pending = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)

        for task in done:
            try:
                task.result()
            except Exception as exc:
                print(f"[websocket] Stream task failed: {exc!r}", flush=True)

    finally:
        if process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 3)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()

        print(
            f"[websocket] Client disconnected; FFmpeg return code={process.returncode}",
            flush=True,
        )


async def main():
    async with serve(
        handler,
        "127.0.0.1",
        9001,
        max_size=2**20,
        ping_interval=20,
        ping_timeout=20,
    ):
        print("[websocket] Media/input server listening on 127.0.0.1:9001", flush=True)
        await asyncio.Future()


if __name__ == "__main__":
    if not PASSWORD:
        raise SystemExit("BROWSER_PASSWORD is required")
    asyncio.run(main())
