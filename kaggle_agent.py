import asyncio, base64, json, os, random, time
import websockets
import server
from server import session

RENDER_URL = os.environ["RENDER_URL"].rstrip("/")
RELAY_SECRET = os.environ["RELAY_SECRET"]

async def run_session(ws):
    await ws.send(json.dumps({"type":"agent-ready"}))
    started = False

    async def heartbeat():
        while True:
            await asyncio.sleep(5)
            await ws.send(json.dumps({"type":"heartbeat"}))

    heartbeat_task = asyncio.create_task(heartbeat())
    async def frames():
        last_error = 0.0
        sent_frames = 0
        while True:
            try:
                if session.stream_cdp is not None:
                    encoded = await asyncio.wait_for(session.next_screencast_frame(), timeout=3.0)
                    if encoded:
                        frame = base64.b64decode(encoded)
                        sent_frames += 1
                        if sent_frames <= 3:
                            print("[stream] CDP JPEG sent:", len(frame), "bytes", flush=True)
                        await ws.send(frame)
                else:
                    page = session.page
                    if page and not page.is_closed():
                        frame = await page.screenshot(
                            type="jpeg", quality=server.QUALITY, timeout=5000
                        )
                        sent_frames += 1
                        if sent_frames <= 3:
                            print("[stream] screenshot JPEG sent:", len(frame), "bytes", flush=True)
                        await ws.send(frame)
                    await asyncio.sleep(1.0 / max(2, min(60, server.FPS)))
            except asyncio.TimeoutError:
                # Send a periodic keyframe when Chromium has no compositor damage.
                page = session.page
                if page and not page.is_closed():
                    try:
                        frame = await page.screenshot(
                            type="jpeg", quality=server.QUALITY, timeout=5000
                        )
                        await ws.send(frame)
                    except Exception:
                        pass
            except Exception as exc:
                now = time.monotonic()
                if now - last_error > 5:
                    last_error = now
                    print("Frame stream warning:", str(exc)[:180], flush=True)
                await asyncio.sleep(0.05)
    frame_task = None
    try:
        async for raw in ws:
            if isinstance(raw, bytes):
                continue
            msg = json.loads(raw)
            kind = msg.get("type")
            if kind == "start" and not started:
                try:
                    profile = server.configure_stream_profile(msg.get("profile", "1080p60"))
                    print("Selected stream profile:", profile, flush=True)
                    await session.start()
                    await session.start_screencast()
                    started = True
                    await ws.send(json.dumps({"type":"agent-ready"}))
                    frame_task = asyncio.create_task(frames())
                except Exception as exc:
                    print("[agent] browser startup failed:", repr(exc), flush=True)
                    await ws.send(json.dumps({"type":"agent-error","message":"Browser startup failed: "+str(exc)[:180]}))
            elif kind == "command" and started:
                result = await session.command(msg)
                if session.stream_page is not session.page:
                    await session.start_screencast()
                if msg.get("command") not in ("gamepad", "pointer", "touch", "keydown", "keyup", "text"):
                    await ws.send(json.dumps({"type":"status","result":result}))
    finally:
        heartbeat_task.cancel()
        try: await heartbeat_task
        except BaseException: pass
        if frame_task:
            frame_task.cancel()
            try: await frame_task
            except BaseException: pass
        await session.close()

async def main():
    uri = RENDER_URL.replace("https://","wss://").replace("http://","ws://") + "/agent"
    delay = 2
    while True:
        try:
            async with websockets.connect(
                uri,
                max_size=32 * 1024 * 1024,
                max_queue=1,
                write_limit=1024 * 1024,
                compression=None,
                ping_interval=15,
                ping_timeout=20,
            ) as ws:
                await ws.send(json.dumps({"secret":RELAY_SECRET}))
                print("Authenticated to Render relay", flush=True)
                delay = 2
                await run_session(ws)
        except Exception as exc:
            print("Relay connection lost:", str(exc)[:200], flush=True)
        await asyncio.sleep(delay)
        delay = min(delay*2, 30)

if __name__ == "__main__":
    asyncio.run(main())
