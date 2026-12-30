import asyncio, hmac, json, os, time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI(docs_url=None, redoc_url=None)
SECRET = os.getenv("RELAY_SECRET", "")
BROWSER_PASSWORD = os.getenv("BROWSER_PASSWORD", "")
agent = None
agent_lock = asyncio.Lock()
viewer_lock = asyncio.Lock()
viewer = None
agent_ready = asyncio.Event()

@app.get("/healthz")
async def health():
    return JSONResponse({"ok": True, "relay_secret_configured": bool(SECRET), "browser_password_configured": bool(BROWSER_PASSWORD), "agent_connected": agent is not None, "agent_ready": agent_ready.is_set()})

@app.get("/")
async def home():
    return FileResponse("/app/login.html", headers={"Cache-Control":"no-store"})

@app.websocket("/agent")
async def agent_socket(ws: WebSocket):
    global agent
    await ws.accept()
    try:
        auth = await asyncio.wait_for(ws.receive_json(), timeout=15)
        supplied = str(auth.get("secret","")) if isinstance(auth,dict) else ""
        if not SECRET or not hmac.compare_digest(supplied, SECRET):
            await ws.close(code=1008, reason="Invalid agent secret")
            return
        async with agent_lock:
            old = agent
            agent = ws
            agent_ready.clear()
        if old and old is not ws:
            try: await old.close(code=4001)
            except Exception: pass
        await ws.send_json({"type":"agent-authenticated"})
        while True:
            message = await ws.receive()
            if message.get("type") == "websocket.disconnect":
                break
            current = viewer
            if current is None:
                continue
            if message.get("bytes") is not None:
                await current.send_bytes(message["bytes"])
            elif message.get("text") is not None:
                try:
                    payload = json.loads(message["text"])
                except Exception:
                    continue
                if payload.get("type") == "agent-ready":
                    agent_ready.set()
                elif payload.get("type") == "agent-error":
                    await current.send_json(payload)
                elif payload.get("type") == "status":
                    await current.send_json(payload)
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    except Exception as exc:
        print("[agent]", repr(exc)[:200], flush=True)
    finally:
        async with agent_lock:
            if agent is ws:
                agent = None
                agent_ready.clear()
        try: await ws.close()
        except Exception: pass

@app.websocket("/ws")
async def client_socket(ws: WebSocket):
    global viewer
    await ws.accept()
    try:
        auth = await asyncio.wait_for(ws.receive_json(), timeout=20)
        supplied = str(auth.get("password","")) if isinstance(auth,dict) else ""
        if not BROWSER_PASSWORD or not hmac.compare_digest(supplied, BROWSER_PASSWORD):
            await ws.send_json({"type":"error","message":"Incorrect access password or gateway not configured."})
            await ws.close(code=1008)
            return
        if agent is None:
            await ws.send_json({"type":"error","message":"Kaggle agent is offline. Start the Kaggle notebook agent and reconnect."})
            await ws.close(code=1013)
            return
        async with viewer_lock:
            viewer = ws
            current_agent = agent
        await current_agent.send_json({"type":"start"})
        await ws.send_json({"type":"progress","message":"Starting Kaggle Chromium…"})
        while True:
            message = await ws.receive_json()
            if message.get("type") == "command":
                if agent is None:
                    await ws.send_json({"type":"error","message":"Kaggle agent disconnected."})
                    break
                await agent.send_json(message)
            elif message.get("type") == "ping":
                await ws.send_json({"type":"pong"})
            elif message.get("type") == "close":
                break
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        print("[viewer]", repr(exc)[:200], flush=True)
    finally:
        async with viewer_lock:
            if viewer is ws:
                viewer = None
        try: await ws.close()
        except Exception: pass
