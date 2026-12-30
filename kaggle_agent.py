import asyncio, json, os, random, time
import websockets
from server import session, WIDTH, HEIGHT, FPS, QUALITY

RENDER_URL = os.environ["RENDER_URL"].rstrip("/")
RELAY_SECRET = os.environ["RELAY_SECRET"]
AGENT_FPS = max(2, min(8, int(os.getenv("AGENT_FPS", "5"))))
AGENT_WIDTH = max(640, min(1280, int(os.getenv("AGENT_WIDTH", "960"))))
AGENT_HEIGHT = max(360, min(720, int(os.getenv("AGENT_HEIGHT", "540"))))

async def run_session(ws):
    await ws.send(json.dumps({"type":"agent-ready"}))
    started = False

    async def heartbeat():
        while True:
            await asyncio.sleep(5)
            await ws.send(json.dumps({"type":"heartbeat"}))

    heartbeat_task = asyncio.create_task(heartbeat())
    async def frames():
        while True:
            page = session.page
            if page and not page.is_closed():
                try:
                    frame = await page.screenshot(type="jpeg", quality=QUALITY, animations="disabled", timeout=7000)
                    await ws.send(frame)
                except Exception as exc:
                    await ws.send(json.dumps({"type":"status","message":"Frame capture: "+str(exc)[:120]}))
            await asyncio.sleep(1.0/AGENT_FPS)
    frame_task = None
    try:
        async for raw in ws:
            if isinstance(raw, bytes):
                continue
            msg = json.loads(raw)
            kind = msg.get("type")
            if kind == "start" and not started:
                try:
                    await session.start()
                    page = session.page
                    await page.goto("https://play.geforcenow.com/mall/", wait_until="domcontentloaded", timeout=45000)
                    started = True
                    await ws.send(json.dumps({"type":"agent-ready"}))
                    frame_task = asyncio.create_task(frames())
                except Exception as exc:
                    await ws.send(json.dumps({"type":"agent-error","message":"Browser startup failed: "+str(exc)[:180]}))
            elif kind == "command" and started:
                result = await session.command(msg)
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
            async with websockets.connect(uri, max_size=8*1024*1024, ping_interval=20, ping_timeout=20) as ws:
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
