import asyncio
import base64
import json
import os
import time

import websockets

import server
from server import session
from nvenc_stream import NvencEncoder, nvenc_available

RENDER_URL = os.getenv("RENDER_URL", "").strip().rstrip("/")
RELAY_SECRET = os.getenv("RELAY_SECRET", "").strip()

if not RENDER_URL:
    raise RuntimeError("Missing RENDER_URL. Set it to https://cloud-chrome-browser.onrender.com.")
if not RENDER_URL.startswith(("https://", "http://")):
    raise RuntimeError("RENDER_URL must start with https:// or http://.")
if not RELAY_SECRET:
    raise RuntimeError("Missing RELAY_SECRET. Set the shared secret from Render; do not print it.")


SEND_LOCK = asyncio.Lock()


async def send_packet(ws, payload):
    async with SEND_LOCK:
        await ws.send(payload)


async def send_json(ws, payload):
    await send_packet(ws, json.dumps(payload, separators=(",", ":")))


async def jpeg_stream(ws):
    last_error = 0.0
    while True:
        try:
            if session.stream_cdp is not None:
                encoded = await asyncio.wait_for(session.next_screencast_frame(), timeout=2.0)
                if encoded:
                    await send_packet(ws, base64.b64decode(encoded))
            else:
                page = session.page
                if page and not page.is_closed():
                    await send_packet(ws, await page.screenshot(type="jpeg", quality=server.QUALITY, timeout=5000))
                await asyncio.sleep(1.0 / max(2, min(60, server.FPS)))
        except asyncio.TimeoutError:
            page = session.page
            if page and not page.is_closed():
                try:
                    await send_packet(ws, await page.screenshot(type="jpeg", quality=server.QUALITY, timeout=5000))
                except Exception:
                    pass
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            now = time.monotonic()
            if now - last_error > 5:
                last_error = now
                print("[jpeg] stream warning:", str(exc)[:180], flush=True)
            await asyncio.sleep(0.05)


async def h264_stream(ws, profile, audio_requested):
    audio_enabled = bool(audio_requested and session.audio_enabled)
    encoder = await NvencEncoder.start(
        width=profile["width"], height=profile["height"],
        fps=profile["fps"], audio_enabled=audio_enabled,
        display=session.display_name,
    )
    if encoder.capture_mode == "mjpeg":
        await session.start_screencast()
    await send_json(ws, {
        "type":"stream-config", "mode":"mse", "mime":encoder.mime,
        "encoder":"NVIDIA T4 H.264 NVENC", "capture":encoder.capture_mode,
        "audio":encoder.audio_enabled, "bitrate":encoder.bitrate,
        "profile":profile["profile"]
    })

    async def feed_frames():
        while True:
            try:
                encoded = await asyncio.wait_for(session.next_screencast_frame(), timeout=2.0)
                if encoded:
                    await encoder.write_jpeg(base64.b64decode(encoded))
            except asyncio.TimeoutError:
                page = session.page
                if page and not page.is_closed():
                    frame = await page.screenshot(type="jpeg", quality=server.QUALITY, timeout=5000)
                    await encoder.write_jpeg(frame)

    async def send_encoded():
        async for chunk in encoder.read_chunks():
            await send_packet(ws, chunk)
        raise RuntimeError("FFmpeg NVENC output ended unexpectedly")

    tasks = [asyncio.create_task(send_encoded(),name="nvenc-mp4-output")]
    if encoder.capture_mode == "mjpeg":
        tasks.append(asyncio.create_task(feed_frames(),name="nvenc-frame-input"))
    try:
        done, pending = await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            error = task.exception()
            if error:
                raise error
        raise RuntimeError("NVENC stream task stopped unexpectedly")
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        await encoder.close()


async def stream_session(ws, profile_name, video_mode, audio_mode):
    try:
        profile = server.configure_stream_profile(profile_name)
        print("[agent] selected profile:",profile,flush=True)
        await session.start()
        if video_mode == "mse" and await nvenc_available():
            try:
                await h264_stream(ws,profile,audio_mode)
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print("[nvenc] failed; switching to JPEG fallback:",str(exc)[:220],flush=True)

        else:
            reason = "not requested" if video_mode != "mse" else "NVENC encoder unavailable"
            print("[nvenc] H.264 unavailable (" + reason + "); using JPEG compatibility fallback",flush=True)
        await session.start_screencast()
        await send_json(ws,{"type":"stream-config","mode":"jpeg","encoder":"JPEG fallback","profile":profile["profile"]})
        await jpeg_stream(ws)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        print("[agent] browser/stream startup failed:",repr(exc)[:300],flush=True)
        try:
            await send_json(ws,{"type":"agent-error","message":"Browser/stream startup failed: "+str(exc)[:180]})
        except Exception:
            pass


async def run_session(ws):
    await send_json(ws,{"type":"agent-ready"})
    started = False
    stream_task = None
    profile_name = "720p60"
    video_mode = "mse"
    audio_mode = False

    async def heartbeat():
        while True:
            await asyncio.sleep(5)
            await send_json(ws,{"type":"heartbeat","ts":time.time()})

    def stream_finished(task):
        nonlocal started, stream_task
        if stream_task is task:
            stream_task = None
            started = False
        if not task.cancelled():
            try:
                task.exception()
            except Exception:
                pass

    heartbeat_task = asyncio.create_task(heartbeat(),name="agent-heartbeat")
    try:
        async for raw in ws:
            if isinstance(raw,bytes):
                continue
            msg = json.loads(raw)
            kind = msg.get("type")
            if kind == "start" and not started:
                started = True
                profile_name = msg.get("profile","720p60")
                video_mode = msg.get("videoMode","mse")
                audio_mode = bool(msg.get("audioMode",False))
                stream_task = asyncio.create_task(
                    stream_session(ws,profile_name,video_mode,audio_mode),
                    name="cloud-chrome-stream",
                )
                stream_task.add_done_callback(stream_finished)
            elif kind == "quality" and started:
                requested = str(msg.get("profile","")).lower()
                if requested in ("720p30","720p60") and requested != profile_name:
                    previous_task = stream_task
                    stream_task = None
                    if previous_task is not None:
                        previous_task.cancel()
                        await asyncio.gather(previous_task,return_exceptions=True)
                    await session.stop_screencast()
                    profile_name = requested
                    print("[agent] adaptive stream profile:",profile_name,flush=True)
                    stream_task = asyncio.create_task(
                        stream_session(ws,profile_name,video_mode,audio_mode),
                        name="cloud-chrome-stream",
                    )
                    stream_task.add_done_callback(stream_finished)
            elif kind == "stream-mode" and started:
                requested_mode = str(msg.get("mode", "")).lower()
                requested_profile = str(msg.get("profile", "")).lower()
                if requested_mode == "jpeg" and video_mode != "jpeg":
                    if requested_profile in ("720p30", "720p60"):
                        profile_name = requested_profile
                    previous_task = stream_task
                    stream_task = None
                    if previous_task is not None:
                        if not previous_task.done():
                            previous_task.cancel()
                        await asyncio.gather(previous_task, return_exceptions=True)
                    await session.stop_screencast()
                    video_mode = "jpeg"
                    audio_mode = False
                    print(
                        "[agent] switching to JPEG compatibility stream without restarting Chromium",
                        flush=True,
                    )
                    stream_task = asyncio.create_task(
                        stream_session(ws, profile_name, video_mode, audio_mode),
                        name="cloud-chrome-stream",
                    )
                    stream_task.add_done_callback(stream_finished)
            elif kind == "stop":
                if stream_task:
                    if not stream_task.done():
                        stream_task.cancel()
                    await asyncio.gather(stream_task,return_exceptions=True)
                    stream_task = None
                await session.close()
                started = False
            elif kind == "command" and started:
                result = await session.command(msg)
                if msg.get("command") == "gamepad" and msg.get("ack"):
                    await send_json(ws,{
                        "type":"gamepad-ack",
                        "seq":msg.get("seq"),
                        "client_ts":msg.get("client_ts")
                    })
                if session.stream_cdp is not None and session.stream_page is not session.page:
                    await session.start_screencast()
                if msg.get("command") not in ("gamepad","pointer","touch","keydown","keyup","text"):
                    await send_json(ws,{"type":"status","result":result})
    finally:
        heartbeat_task.cancel()
        await asyncio.gather(heartbeat_task,return_exceptions=True)
        if stream_task:
            stream_task.cancel()
            await asyncio.gather(stream_task,return_exceptions=True)
        await session.close()


async def main():
    uri = RENDER_URL.replace("https://", "wss://").replace("http://", "ws://") + "/agent"
    delay = 2
    while True:
        try:
            async with websockets.connect(
                uri,
                max_size=32 * 1024 * 1024,
                max_queue=1,
                write_limit=256 * 1024,
                compression=None,
                ping_interval=15,
                ping_timeout=20,
                open_timeout=15,
                close_timeout=5,
            ) as ws:
                await send_json(ws, {"secret": RELAY_SECRET})
                try:
                    raw_ack = await asyncio.wait_for(ws.recv(), timeout=12)
                except asyncio.TimeoutError as exc:
                    raise RuntimeError("Render relay did not confirm the agent handshake within 12 seconds") from exc
                if isinstance(raw_ack, bytes):
                    raise RuntimeError("Render relay returned an invalid binary authentication response")
                try:
                    ack = json.loads(raw_ack)
                except Exception as exc:
                    raise RuntimeError("Render relay returned an invalid authentication response") from exc
                if ack.get("type") != "agent-authenticated":
                    rejection = ack.get("message") or "Render relay rejected the Cloud Chrome agent"
                    if ack.get("type") == "agent-error":
                        print("Relay rejected this agent; stopping retries:", str(rejection)[:240], flush=True)
                        return
                    raise RuntimeError(rejection)
                print("Authenticated to Render relay; control channel ready", flush=True)
                delay = 2
                await run_session(ws)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print("Relay connection failed:", str(exc)[:240], flush=True)
        await asyncio.sleep(delay)
        delay = min(delay * 2, 30)


if __name__ == "__main__":
    asyncio.run(main())
