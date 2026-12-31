import asyncio, hmac, json, os, secrets, time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from starlette.websockets import WebSocketState

app = FastAPI(docs_url=None, redoc_url=None)
SECRET = os.getenv("RELAY_SECRET", "")
BROWSER_PASSWORD = os.getenv("BROWSER_PASSWORD", "")
agent = None
viewer = None
controller = None
pair_pin = ""
pair_expires = 0.0
agent_lock = asyncio.Lock()
viewer_lock = asyncio.Lock()
controller_lock = asyncio.Lock()
agent_send_lock = asyncio.Lock()
viewer_send_lock = asyncio.Lock()
controller_send_lock = asyncio.Lock()
agent_ready = asyncio.Event()
agent_last_seen = 0.0
AGENT_STALE_SECONDS = max(15, int(os.getenv("AGENT_STALE_SECONDS", "30")))
# Keep the MSE queue deliberately short: stale video is worse than a clean reconnect.
# 24 x 16 KiB chunks ~= 384 KiB, limiting avoidable TV-side backlog.
MSE_FRAME_QUEUE_SIZE = 24
pin_attempts = {}
browser_login_attempts = {}

def browser_login_blocked(ip):
    now = time.time()
    entries = [stamp for stamp in browser_login_attempts.get(ip, []) if now - stamp < 60]
    browser_login_attempts[ip] = entries
    return len(entries) >= 10

def record_browser_login_failure(ip):
    now = time.time()
    entries = [stamp for stamp in browser_login_attempts.get(ip, []) if now - stamp < 60]
    entries.append(now)
    browser_login_attempts[ip] = entries

async def send_agent(payload):
    async with agent_send_lock:
        current = agent
        if current is None:
            return False
        try:
            await current.send_json(payload)
            return True
        except Exception:
            return False

async def send_viewer(payload):
    async with viewer_send_lock:
        current = viewer
        if current is None:
            return False
        try:
            await current.send_json(payload)
            return True
        except Exception:
            return False

async def send_client(ws, payload):
    async with viewer_send_lock:
        if viewer is not ws:
            return False
        try:
            await ws.send_json(payload)
            return True
        except Exception:
            return False

async def send_controller(payload):
    async with controller_send_lock:
        current = controller
        if current is None:
            return False
        try:
            await current.send_json(payload)
            return True
        except Exception:
            return False

def clean_axis_values(values):
    if not isinstance(values, list):
        return [0.0, 0.0, 0.0, 0.0]
    result = []
    for value in values[:8]:
        try:
            result.append(max(-1.0, min(1.0, float(value))))
        except (TypeError, ValueError):
            result.append(0.0)
    return result

def clean_button_values(values):
    if not isinstance(values, list):
        return [0.0] * 17
    result = []
    for value in values[:17]:
        try:
            result.append(max(0.0, min(1.0, float(value))))
        except (TypeError, ValueError):
            result.append(0.0)
    return result

def pin_rate_limited(ip):
    now = time.time()
    entries = [stamp for stamp in pin_attempts.get(ip, []) if now - stamp < 60]
    pin_attempts[ip] = entries
    return len(entries) >= 10


def record_pin_failure(ip):
    now = time.time()
    entries = [stamp for stamp in pin_attempts.get(ip, []) if now - stamp < 60]
    entries.append(now)
    pin_attempts[ip] = entries

@app.get("/healthz")
async def health():
    return JSONResponse({
        "ok": True,
        "relay_secret_configured": bool(SECRET),
        "browser_password_configured": bool(BROWSER_PASSWORD),
        "agent_connected": agent is not None,
        "agent_ready": agent_ready.is_set(),
        "agent_age_seconds": None if not agent_last_seen else round(max(0.0, time.monotonic() - agent_last_seen), 1),
        "viewer_connected": viewer is not None,
        "controller_connected": controller is not None,
        "pairing_active": bool(pair_pin and time.time() < pair_expires)
    })

@app.get("/")
async def home():
    return FileResponse("/app/login.html", headers={"Cache-Control": "no-store"})

@app.get("/controller")
async def controller_home():
    return FileResponse("/app/controller.html", headers={"Cache-Control": "no-store"})

@app.websocket("/agent")
async def agent_socket(ws: WebSocket):
    global agent, agent_last_seen
    await ws.accept()
    forward_task = None
    registered = False
    frame_queue = asyncio.Queue(maxsize=MSE_FRAME_QUEUE_SIZE)
    stream_mode = "jpeg"
    mse_fallback_requested = False
    blocked_viewer = None

    async def close_slow_viewer(target):
        try:
            await target.close(code=1013, reason="TV stream could not keep up; reconnect")
        except Exception:
            pass
    try:
        auth = await asyncio.wait_for(ws.receive_json(), timeout=15)
        supplied = str(auth.get("secret", "")) if isinstance(auth, dict) else ""
        if not SECRET or not hmac.compare_digest(supplied, SECRET):
            print("[relay] rejected agent authentication: secret mismatch", flush=True)
            try:
                await ws.send_json({
                    "type": "agent-error",
                    "message": "Render relay rejected the agent: RELAY_SECRET does not match."
                })
            except Exception:
                pass
            await ws.close(code=1008, reason="Invalid agent secret")
            return

        old = None
        busy = False
        async with agent_lock:
            current = agent
            age = (time.monotonic() - agent_last_seen) if agent_last_seen else float("inf")
            if current is not None and current is not ws and age < AGENT_STALE_SECONDS:
                busy = True
            else:
                old = current
                agent = ws
                agent_last_seen = time.monotonic()
                agent_ready.clear()
                registered = True

        if busy:
            print("[relay] rejected competing agent; active connection age:", round(age, 1), "seconds", flush=True)
            try:
                await ws.send_json({
                    "type": "agent-error",
                    "message": "Another Cloud Chrome agent is already connected. Stop the old Colab/Kaggle agent first."
                })
            except Exception:
                pass
            await ws.close(code=4009, reason="Agent already connected")
            return

        if old and old is not ws:
            try:
                await old.close(code=4001, reason="Stale agent connection replaced")
            except Exception:
                pass

        remote = ws.client.host if ws.client else "unknown"
        print("[relay] agent authenticated from", remote, flush=True)
        await ws.send_json({"type": "agent-authenticated"})

        async def forward_latest_frames():
            nonlocal blocked_viewer
            while True:
                frame = await frame_queue.get()
                current_viewer = viewer
                if current_viewer is None or current_viewer is blocked_viewer:
                    continue
                try:
                    async with viewer_send_lock:
                        if viewer is current_viewer and current_viewer is not blocked_viewer:
                            await asyncio.wait_for(current_viewer.send_bytes(frame), timeout=8)
                except Exception as exc:
                    if viewer is current_viewer:
                        blocked_viewer = current_viewer
                        print("[relay] TV consumer is too slow; restarting viewer:", str(exc)[:140], flush=True)
                        asyncio.create_task(close_slow_viewer(current_viewer))
                    else:
                        print("[relay] frame forwarding:", str(exc)[:140], flush=True)

        forward_task = asyncio.create_task(forward_latest_frames(), name="relay-frame-forwarder")
        while True:
            message = await ws.receive()
            if message.get("type") == "websocket.disconnect":
                print("[relay] agent websocket closed: code", message.get("code"), "reason:", str(message.get("reason") or "")[:120], flush=True)
                break
            agent_last_seen = time.monotonic()

            # Control/status messages must be processed even before a TV viewer connects.
            if blocked_viewer is not None and viewer is not blocked_viewer:
                blocked_viewer = None
            if message.get("bytes") is not None:
                current_viewer = viewer
                if current_viewer is None or current_viewer is blocked_viewer:
                    continue
                if stream_mode == "mse":
                    # MP4 chunks cannot be dropped safely. Ask the agent to switch
                    # transports in place before disconnecting the TV or Chromium.
                    if mse_fallback_requested:
                        continue
                    try:
                        frame_queue.put_nowait(message["bytes"])
                    except asyncio.QueueFull:
                        queued_chunks = frame_queue.qsize()
                        while not frame_queue.empty():
                            try:
                                frame_queue.get_nowait()
                            except asyncio.QueueEmpty:
                                break
                        mse_fallback_requested = True
                        print(
                            "[relay] MSE queue full (", queued_chunks,
                            "chunks); requesting in-place 720p30 JPEG fallback",
                            flush=True,
                        )
                        sent = await send_agent({
                            "type": "stream-mode", "mode": "jpeg", "profile": "720p30"
                        })
                        if not sent:
                            blocked_viewer = current_viewer
                            print("[relay] in-place fallback could not reach agent; reconnecting slow TV viewer", flush=True)
                            asyncio.create_task(close_slow_viewer(current_viewer))
                else:
                    # JPEG frames are independent: retain only the newest frame.
                    while not frame_queue.empty():
                        try:
                            frame_queue.get_nowait()
                        except asyncio.QueueEmpty:
                            break
                    try:
                        frame_queue.put_nowait(message["bytes"])
                    except asyncio.QueueFull:
                        pass
            elif message.get("text") is not None:
                try:
                    payload = json.loads(message["text"])
                except Exception:
                    continue
                kind = payload.get("type")
                if kind == "agent-ready":
                    agent_ready.set()
                    print("[relay] agent control channel ready", flush=True)
                elif kind == "stream-config":
                    if viewer is not blocked_viewer:
                        blocked_viewer = None
                    stream_mode = "mse" if payload.get("mode") == "mse" else "jpeg"
                    mse_fallback_requested = False
                    print("[relay] stream configured:", stream_mode,
                          "capture:", payload.get("capture", "unknown"),
                          "bitrate:", payload.get("bitrate", "unknown"), flush=True)
                    while not frame_queue.empty():
                        try:
                            frame_queue.get_nowait()
                        except asyncio.QueueEmpty:
                            break
                    await send_viewer(payload)
                elif kind == "gamepad-ack":
                    await send_controller(payload)
                elif kind in ("agent-error", "status"):
                    if kind == "agent-error":
                        print("[relay] agent reported:", str(payload.get("message", ""))[:220], flush=True)
                    await send_viewer(payload)
                elif kind == "heartbeat":
                    pass
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    except Exception as exc:
        print("[agent]", repr(exc)[:220], flush=True)
    finally:
        if forward_task is not None:
            forward_task.cancel()
            await asyncio.gather(forward_task, return_exceptions=True)
        lost_current_agent = False
        if registered:
            async with agent_lock:
                if agent is ws:
                    agent = None
                    agent_last_seen = 0.0
                    agent_ready.clear()
                    lost_current_agent = True
        if lost_current_agent:
            print("[relay] active Cloud Chrome agent disconnected", flush=True)
            await send_viewer({
                "type": "error",
                "message": "Cloud Chrome agent disconnected. The TV will reconnect when the notebook agent is available."
            })
            current_viewer = viewer
            if current_viewer is not None:
                try:
                    await current_viewer.close(code=1013, reason="Cloud Chrome agent disconnected")
                except Exception:
                    pass
        # The old connection may already have been closed during stale-agent takeover.
        try:
            if ws.application_state == WebSocketState.CONNECTED:
                await ws.close()
        except Exception:
            pass

@app.websocket("/ws")
async def client_socket(ws: WebSocket):
    global viewer, controller, pair_pin, pair_expires
    await ws.accept()
    local_controller = None
    try:
        auth = await asyncio.wait_for(ws.receive_json(), timeout=20)
        supplied = str(auth.get("password", "")) if isinstance(auth, dict) else ""
        ip = ws.client.host if ws.client else "unknown"
        if browser_login_blocked(ip):
            print("[viewer] blocked repeated password attempts from", ip, flush=True)
            await ws.send_json({"type": "error", "message": "Too many password attempts. Wait one minute and try again."})
            await ws.close(code=1008)
            return
        if not BROWSER_PASSWORD or not hmac.compare_digest(supplied, BROWSER_PASSWORD):
            record_browser_login_failure(ip)
            print("[viewer] rejected login: invalid browser password", flush=True)
            await ws.send_json({"type": "error", "message": "Incorrect access password or gateway not configured."})
            await ws.close(code=1008)
            return
        browser_login_attempts.pop(ip, None)
        current_agent = agent
        if current_agent is None:
            print("[viewer] login blocked: no agent connected", flush=True)
            await ws.send_json({"type": "error", "message": "Cloud Chrome agent is offline. Start the Colab notebook agent and reconnect."})
            await ws.close(code=1013)
            return
        if not agent_ready.is_set():
            try:
                await asyncio.wait_for(agent_ready.wait(), timeout=10)
            except asyncio.TimeoutError:
                print("[viewer] login blocked: agent control handshake timed out", flush=True)
                await ws.send_json({
                    "type": "error",
                    "message": "Cloud Chrome agent connected but did not complete its control-channel handshake. Check the Colab agent output."
                })
                await ws.close(code=1013)
                return
        if agent is not current_agent or not agent_ready.is_set():
            await ws.send_json({"type": "error", "message": "Cloud Chrome agent connection changed. Reconnect once the notebook agent is ready."})
            await ws.close(code=1013)
            return

        old_viewer = None
        async with viewer_lock:
            old_viewer = viewer
            viewer = ws
            pair_pin = f"{secrets.randbelow(1000000):06d}"
            pair_expires = time.time() + 6 * 60 * 60
            async with controller_lock:
                local_controller = controller
                controller = None
        if old_viewer and old_viewer is not ws:
            try:
                await old_viewer.close(code=4001, reason="Replaced by a new TV session")
            except Exception:
                pass
            # Force a fresh codec/profile handshake for the replacement TV viewer.
            await send_agent({"type": "stop"})
        if local_controller:
            try:
                await local_controller.close(code=4001, reason="TV session restarted")
            except Exception:
                pass
            await send_agent({
                "type": "command", "command": "gamepad", "connected": False,
                "axes": [0, 0, 0, 0], "buttons": [0] * 17
            })

        print("[viewer] TV client authenticated; preparing browser session", flush=True)
        profile = str(auth.get("profile", "720p60")).lower()
        allowed_profiles = (
            "720p30", "720p60", "720p120", "1080p30", "1080p60",
            "1080p120", "1440p60", "4k30"
        )
        if profile not in allowed_profiles:
            profile = "720p60"
        video_mode = "mse" if auth.get("videoMode") == "mse" else "jpeg"
        audio_mode = bool(auth.get("audioMode")) and video_mode == "mse"
        started = await send_agent({
            "type": "start", "profile": profile,
            "videoMode": video_mode, "audioMode": audio_mode
        })
        if not started:
            print("[viewer] failed to deliver browser start command to agent", flush=True)
            await send_client(ws, {"type": "error", "message": "Could not send browser start command to the Cloud Chrome agent. Check the agent connection and reconnect."})
            await ws.close(code=1013)
            return
        await send_client(ws, {
            "type": "pairing",
            "pin": pair_pin,
            "controller_url": "/controller",
            "expires_in": 21600,
            "profile": profile
        })
        print("[viewer] browser start command delivered; profile:", profile, "video mode:", video_mode, flush=True)
        await send_client(ws, {"type": "progress", "message": "Starting Cloud Chrome browser…"})
        while True:
            message = await ws.receive_json()
            if message.get("type") == "command":
                if agent is None:
                    await send_client(ws, {"type": "error", "message": "Kaggle agent disconnected."})
                    break
                await send_agent(message)
            elif message.get("type") == "ping":
                await send_client(ws, {"type": "pong"})
            elif message.get("type") == "quality":
                requested = str(message.get("profile", "")).lower()
                if requested in ("720p30", "720p60"):
                    await send_agent({"type": "quality", "profile": requested})
            elif message.get("type") == "stream-mode":
                requested_mode = str(message.get("mode", "")).lower()
                requested_profile = str(message.get("profile", "")).lower()
                if requested_mode == "jpeg":
                    payload = {"type": "stream-mode", "mode": "jpeg"}
                    if requested_profile in ("720p30", "720p60"):
                        payload["profile"] = requested_profile
                    reason = str(message.get("reason", ""))[:140]
                    print("[viewer] in-place JPEG fallback requested:", reason, flush=True)
                    await send_agent(payload)
            elif message.get("type") == "close":
                break
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        print("[viewer]", repr(exc)[:200], flush=True)
    finally:
        old_controller = None
        stop_agent = False
        async with viewer_lock:
            if viewer is ws:
                viewer = None
                stop_agent = True
                pair_pin = ""
                pair_expires = 0.0
                async with controller_lock:
                    old_controller = controller
                    controller = None
        if old_controller:
            try:
                await old_controller.close(code=4001, reason="TV session ended")
            except Exception:
                pass
            await send_agent({
                "type": "command", "command": "gamepad", "connected": False,
                "axes": [0, 0, 0, 0], "buttons": [0] * 17
            })
        if stop_agent and viewer is None:
            await send_agent({"type":"stop"})
        try:
            await ws.close()
        except Exception:
            pass

@app.websocket("/controller/ws")
async def controller_socket(ws: WebSocket):
    global controller
    await ws.accept()
    authenticated = False
    try:
        auth = await asyncio.wait_for(ws.receive_json(), timeout=20)
        supplied = str(auth.get("pin", "")).strip() if isinstance(auth, dict) else ""
        ip = ws.client.host if ws.client else "unknown"
        if pin_rate_limited(ip):
            await ws.send_json({"type": "error", "message": "Too many PIN attempts. Wait one minute and try again."})
            await ws.close(code=1008)
            return
        pin_valid = (
            supplied.isdigit()
            and len(supplied) == 6
            and bool(pair_pin)
            and time.time() < pair_expires
            and hmac.compare_digest(supplied, pair_pin)
        )
        if not pin_valid:
            record_pin_failure(ip)
            await ws.send_json({"type": "error", "message": "Invalid or expired PIN. Check the code shown on the TV."})
            await ws.close(code=1008)
            return
        if viewer is None or agent is None:
            await ws.send_json({"type": "error", "message": "The TV session is no longer active. Reconnect the TV and try again."})
            await ws.close(code=1013)
            return
        pin_attempts.pop(ip, None)

        old_controller = None
        async with controller_lock:
            old_controller = controller
            controller = ws
            authenticated = True
        if old_controller and old_controller is not ws:
            try:
                await old_controller.close(code=4001, reason="Controller replaced")
            except Exception:
                pass

        await ws.send_json({"type": "connected", "message": "Phone controller connected"})
        await send_viewer({"type": "controller-status", "connected": True})
        await send_agent({
            "type": "command", "command": "gamepad", "connected": True,
            "axes": [0, 0, 0, 0], "buttons": [0] * 17
        })

        while True:
            message = await ws.receive_json()
            if not isinstance(message, dict):
                continue
            if message.get("type") == "ping":
                await ws.send_json({"type": "pong", "sent_at": message.get("sent_at")})
            elif message.get("type") == "gamepad":
                if controller is not ws:
                    break
                axes = clean_axis_values(message.get("axes"))
                buttons = clean_button_values(message.get("buttons"))
                packet = {
                    "type": "command", "command": "gamepad", "connected": True,
                    "axes": axes, "buttons": buttons
                }
                if message.get("ack") is True:
                    try:
                        packet["ack"] = True
                        packet["seq"] = int(message.get("seq", 0))
                        packet["client_ts"] = float(message.get("client_ts", 0))
                    except (TypeError, ValueError, OverflowError):
                        packet.pop("ack", None)
                        packet.pop("seq", None)
                        packet.pop("client_ts", None)
                await send_agent(packet)
            elif message.get("type") == "disconnect":
                break
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    except Exception as exc:
        print("[controller]", repr(exc)[:200], flush=True)
    finally:
        was_owner = False
        async with controller_lock:
            if controller is ws:
                controller = None
                was_owner = True
        if authenticated and was_owner:
            await send_agent({
                "type": "command", "command": "gamepad", "connected": False,
                "axes": [0, 0, 0, 0], "buttons": [0] * 17
            })
            await send_viewer({"type": "controller-status", "connected": False})
        try:
            await ws.close()
        except Exception:
            pass
