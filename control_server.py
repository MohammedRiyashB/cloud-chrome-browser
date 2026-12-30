#!/usr/bin/env python3
"""Legacy standalone FFmpeg/Xdotool controller; not used by the current Render image."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
from http.cookies import SimpleCookie

from websockets.asyncio.server import serve

USER = os.environ.get("BROWSER_USER", "browser")
PASSWORD = os.environ.get("BROWSER_PASSWORD", "")
COOKIE = "cloud_chrome_session"
MAX_CONTROL_MESSAGE = 16 * 1024
CONTROL_EVENTS_PER_SECOND = 60
_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_]{1,24}$")
_INTEGER_PATTERN = re.compile(r"^-?\d{1,7}$")
_PROCESS_LIMIT = asyncio.Semaphore(4)


def token() -> str:
    return hmac.new(
        PASSWORD.encode(),
        ("cloud-chrome-session:" + USER).encode(),
        hashlib.sha256,
    ).hexdigest()


def authenticated(headers) -> bool:
    jar = SimpleCookie()
    try:
        jar.load(headers.get("Cookie", ""))
    except Exception:
        return False
    item = jar.get(COOKIE)
    return bool(item and PASSWORD and hmac.compare_digest(item.value, token()))


def _integer(value, minimum: int, maximum: int) -> int:
    if isinstance(value, bool):
        raise ValueError("Boolean is not a numeric control value")
    if isinstance(value, int):
        result = value
    elif isinstance(value, str) and _INTEGER_PATTERN.fullmatch(value.strip()):
        result = int(value.strip())
    else:
        raise ValueError("Invalid numeric control value")
    return max(minimum, min(result, maximum))


def build_input_command(message: str) -> tuple[str, ...] | None:
    """Validate one JSON event and map it to a fixed xdotool argv tuple."""
    if not isinstance(message, str):
        return None
    try:
        if len(message.encode("utf-8")) > MAX_CONTROL_MESSAGE:
            return None
        data = json.loads(message)
    except (json.JSONDecodeError, UnicodeError):
        return None
    if not isinstance(data, dict):
        return None

    event_type = data.get("type")
    try:
        if event_type == "move":
            x = _integer(data.get("x", 0), 0, 4096)
            y = _integer(data.get("y", 0), 0, 2160)
            return ("xdotool", "mousemove", str(x), str(y))
        if event_type in ("down", "up"):
            key = data.get("key", "")
            if not isinstance(key, str) or not _KEY_PATTERN.fullmatch(key):
                return None
            action = "keydown" if event_type == "down" else "keyup"
            return ("xdotool", action, key)
        if event_type == "click":
            button = _integer(data.get("button", 1), 1, 3)
            return ("xdotool", "click", str(button))
        if event_type == "wheel":
            delta = _integer(data.get("delta", 0), -100000, 100000)
            if delta == 0:
                return None
            return ("xdotool", "click", "4" if delta < 0 else "5")
        if event_type == "text":
            value = data.get("value", "")
            if not isinstance(value, str):
                return None
            safe_value = "".join(
                char for char in value
                if char in "\t\n" or ord(char) >= 32
            )[:120]
            if not safe_value:
                return None
            return (
                "xdotool", "type", "--clearmodifiers", "--delay", "1",
                safe_value,
            )
    except ValueError:
        return None
    return None


async def run(*args: str) -> None:
    """Run one fixed-argv input command with timeout and child cleanup."""
    async with _PROCESS_LIMIT:
        process = None
        try:
            process = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                await asyncio.wait_for(process.wait(), timeout=1.5)
            except asyncio.TimeoutError:
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
                try:
                    await asyncio.wait_for(process.wait(), timeout=0.5)
                except asyncio.TimeoutError:
                    try:
                        process.kill()
                    except ProcessLookupError:
                        pass
                    await process.wait()
        except (FileNotFoundError, OSError) as exc:
            print(f"[control] input command failed: {exc!r}", flush=True)
            if process is not None and process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                await process.wait()


async def handle_input(message: str) -> None:
    command = build_input_command(message)
    if command:
        await run(*command)


def _env_dimension(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default
    return max(minimum, min(value, maximum))


async def handler(ws):
    peer = getattr(ws, "remote_address", None)
    if not authenticated(ws.request.headers):
        print(f"[websocket] Rejected unauthenticated connection from {peer}", flush=True)
        await ws.close(code=4401, reason="Login required")
        return

    print(f"[websocket] Authenticated client connected from {peer}", flush=True)

    source_width = _env_dimension("SCREEN_WIDTH", 1366, 320, 8192)
    source_height = _env_dimension("SCREEN_HEIGHT", 768, 240, 8192)
    video_width = _env_dimension("VIDEO_WIDTH", 1280, 320, 7680)
    video_height = _env_dimension("VIDEO_HEIGHT", 720, 240, 4320)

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
        event_times = []
        loop = asyncio.get_running_loop()
        try:
            async for message in ws:
                now = loop.time()
                event_times[:] = [stamp for stamp in event_times if now - stamp < 1.0]
                if len(event_times) >= CONTROL_EVENTS_PER_SECOND:
                    continue
                event_times.append(now)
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
        max_size=MAX_CONTROL_MESSAGE,
        max_queue=8,
        ping_interval=20,
        ping_timeout=20,
    ):
        print("[websocket] Media/input server listening on 127.0.0.1:9001", flush=True)
        await asyncio.Future()


if __name__ == "__main__":
    if not PASSWORD:
        raise SystemExit("BROWSER_PASSWORD is required")
    asyncio.run(main())
