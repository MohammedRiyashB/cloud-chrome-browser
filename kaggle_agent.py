import asyncio, json, os, random, time
import websockets
import server
from server import session

RENDER_URL = os.environ["RENDER_URL"].rstrip("/")
RELAY_SECRET = os.environ["RELAY_SECRET"]

# Fail closed unless Kaggle's real public egress IP geolocates to India.
# No VPN, proxy, or alternate-region fallback is configured here.
def verify_indian_egress():
    import json
    import urllib.request
    endpoint = "https://ipwho.is/"
    request = urllib.request.Request(endpoint, headers={"User-Agent": "CloudChrome/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            info = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError("Could not verify Kaggle public IP country; refusing to connect.") from exc
    if not info.get("success") or str(info.get("country_code", "")).upper() != "IN":
        country = info.get("country_code", "unknown")
        raise RuntimeError("Kaggle egress IP is not verified as India (country=" + str(country) + "). No VPN/proxy fallback. Stop.")
    print("Verified Indian public egress IP. Country: India.", flush=True)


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
            frame_started = time.monotonic()
            page = session.page
            if page and not page.is_closed():
                try:
                    frame = await page.screenshot(type="jpeg", quality=server.QUALITY, timeout=7000)
                    await ws.send(frame)
                except Exception as exc:
                    await ws.send(json.dumps({"type":"status","message":"Frame capture: "+str(exc)[:120]}))
            interval = 1.0 / max(2, min(20, server.FPS))
            await asyncio.sleep(max(0.0, interval - (time.monotonic() - frame_started)))
    frame_task = None
    try:
        async for raw in ws:
            if isinstance(raw, bytes):
                continue
            msg = json.loads(raw)
            kind = msg.get("type")
            if kind == "start" and not started:
                try:
                    profile = server.configure_stream_profile(msg.get("profile", "1080p"))
                    print("Selected stream profile:", profile, flush=True)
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
                if msg.get("command") not in ("gamepad", "pointer", "keydown", "keyup", "text"):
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
    verify_indian_egress()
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
