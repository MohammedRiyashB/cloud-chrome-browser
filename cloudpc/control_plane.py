"""Render HTTPS/WSS signaling plane. Desktop video is never proxied by Render."""
from __future__ import annotations
import base64,hashlib,hmac,json,os,secrets,time
from collections import defaultdict,deque
from pathlib import Path
from typing import Any
from fastapi import FastAPI,Header,HTTPException,Request,WebSocket,WebSocketDisconnect
from fastapi.responses import FileResponse
from cloudpc.security.sessions import SessionRegistry

ROOT=Path(__file__).resolve().parent
TV_PAGE=ROOT/"web"/"tv"/"index.html"
PHONE_PAGE=ROOT/"web"/"phone"/"index.html"
app=FastAPI(title="Windows 11 Cloud PC",version="3.1.0",docs_url=None,redoc_url=None)
registry=SessionRegistry()
rates:dict[str,deque[float]]=defaultdict(deque)
pin_failures:dict[str,deque[float]]=defaultdict(deque)
phone_ip_failures:dict[str,deque[float]]=defaultdict(deque)
tv_ip_failures:dict[str,deque[float]]=defaultdict(deque)

async def disconnect_phone_clients(state,reason:str):
    """Close existing phone peers and release their host-side input sessions."""
    peers=[(peer,ws) for peer,ws in tuple(state.clients.items())
           if state.client_roles.get(peer)=="phone"]
    for peer,ws in peers:
        await safe_send(state.host,{"type":"client_left","peer_id":peer,"role":"phone"})
        if state.clients.get(peer) is ws:
            state.clients.pop(peer,None)
            state.client_roles.pop(peer,None)
        try:
            await ws.close(code=1008,reason=reason)
        except Exception:
            pass
    if peers:
        for peer,ws in tuple(state.clients.items()):
            if state.client_roles.get(peer)=="tv":
                await safe_send(ws,{"type":"controller_status","connected":False})

async def disconnect_tv_clients(state,reason:str):
    """Replace old TV viewers without stopping the Windows VM host."""
    peers=[(peer,ws) for peer,ws in tuple(state.clients.items())
           if state.client_roles.get(peer)=="tv"]
    for peer,ws in peers:
        await safe_send(state.host,{"type":"client_left","peer_id":peer,"role":"tv"})
        if state.clients.get(peer) is ws:
            state.clients.pop(peer,None)
            state.client_roles.pop(peer,None)
        try:
            await ws.close(code=1008,reason=reason)
        except Exception:
            pass

async def disconnect_phone_clients(state,reason:str):
    """Close existing phone peers and release their host-side input sessions."""
    peers=[(peer,ws) for peer,ws in tuple(state.clients.items())
           if state.client_roles.get(peer)=="phone"]
    for peer,ws in peers:
        await safe_send(state.host,{"type":"client_left","peer_id":peer,"role":"phone"})
        if state.clients.get(peer) is ws:
            state.clients.pop(peer,None)
            state.client_roles.pop(peer,None)
        try:
            await ws.close(code=1008,reason=reason)
        except Exception:
            pass
    if peers:
        for peer,ws in tuple(state.clients.items()):
            if state.client_roles.get(peer)=="tv":
                await safe_send(ws,{"type":"controller_status","connected":False})


@app.get("/healthz")
def health():
    return {"ok":True,"service":"windows-11-cloud-pc","control_plane":"available","signaling":"available","video_relay":False}

@app.get("/api/status")
def status():
    return {"product":"Windows 11 Cloud PC","stage":"remote-desktop-v1-code","vm_boot":"host-side,not-live-reported",
        "desktop_stream":"implemented-not-live","tv_mouse_input":"implemented-not-live",
        "phone_keyboard_input":"implemented-not-live","active_sessions":sum(s.expires_at>int(time.time()) for s in registry.sessions.values()),
        "video_relay":False,"session_backend":"single-process-memory"}

def api_key_ok(candidate):
    expected=os.getenv("CLOUDPC_API_KEY","")
    return bool(expected and candidate and secrets.compare_digest(expected,candidate))

@app.post("/api/sessions")
async def create_session(request:Request,x_api_key:str|None=Header(default=None)):
    if not api_key_ok(x_api_key):
        raise HTTPException(401,"Invalid API key or CLOUDPC_API_KEY is not configured")
    try:
        body=await request.json()
    except Exception:
        body={}
    ttl=body.get("ttl_seconds",43200) if isinstance(body,dict) else 43200
    if type(ttl) is not int:
        raise HTTPException(400,"ttl_seconds must be an integer")
    try:
        state,tokens,phone_pin=registry.create(ttl)
    except RuntimeError as exc:
        raise HTTPException(429,str(exc)) from exc
    return {
        "session_id":state.session_id,
        "expires_at":state.expires_at,
        "tokens":tokens,
        "clients":{"tv":"/tv","phone":"/controller"},
    }

@app.post("/api/sessions/{session_id}/phone-auth")
async def authenticate_phone(session_id:str,request:Request):
    state=registry.get(session_id)
    if not state:
        raise HTTPException(404,"Session not found or expired")
    now=time.monotonic()
    failures=pin_failures[session_id]
    while failures and now-failures[0]>60:
        failures.popleft()
    if len(failures)>=8:
        raise HTTPException(429,"Too many incorrect PIN attempts. Wait one minute and retry.")
    try:
        body=await request.json()
    except Exception:
        body={}
    pin=body.get("pin","") if isinstance(body,dict) else ""
    if not registry.authenticate_phone_pin(state,pin):
        failures.append(now)
        raise HTTPException(401,"Incorrect six-digit phone PIN")
    failures.clear()
    await disconnect_phone_clients(state,"A different phone paired with this PIN")
    return {"phone_token":registry.issue_phone_token(state)}


@app.post("/api/tv-auth")
async def authenticate_tv_by_access_code(request:Request):
    """Authenticate the TV and issue a fresh phone pairing PIN."""
    client_ip=(request.headers.get("x-forwarded-for","").split(",")[0].strip()
               or (request.client.host if request.client else "unknown"))
    now=time.monotonic()
    failures=tv_ip_failures[client_ip]
    while failures and now-failures[0]>60:
        failures.popleft()
    if len(failures)>=8:
        raise HTTPException(429,"Too many login attempts. Wait one minute and retry.")
    try:
        body=await request.json()
    except Exception:
        body={}
    access_code=body.get("access_code","") if isinstance(body,dict) else ""
    state=registry.find_by_token("tv",access_code)
    if not state:
        failures.append(now)
        raise HTTPException(401,"Invalid TV access password")
    failures.clear()
    fresh_pin=registry.rotate_phone_pin(state)
    # A new TV login resets the prior phone pairing, matching the original flow.
    await disconnect_phone_clients(state,"New TV pairing PIN generated")
    for peer,ws in tuple(state.clients.items()):
        if state.client_roles.get(peer)=="tv":
            await safe_send(ws,{"type":"pairing","pin":fresh_pin,"phone_url":"/controller"})
    state.last_seen=int(time.time())
    return {
        "session_id":state.session_id,
        "tv_token":access_code,
        "phone_pin":fresh_pin,
        "phone_url":"/controller",
        "pin_expires_at":state.phone_pin_expires_at,
        "expires_at":state.expires_at,
    }

@app.post("/api/phone-auth")
async def authenticate_phone_by_pin(request:Request):
    """Pair a phone using only the six-digit PIN displayed by the Cloud PC host."""
    client_ip=(request.headers.get("x-forwarded-for","").split(",")[0].strip()
               or (request.client.host if request.client else "unknown"))
    now=time.monotonic()
    failures=phone_ip_failures[client_ip]
    while failures and now-failures[0]>60:
        failures.popleft()
    if len(failures)>=8:
        raise HTTPException(429,"Too many PIN attempts. Wait one minute and retry.")
    try:
        body=await request.json()
    except Exception:
        body={}
    pin=body.get("pin","") if isinstance(body,dict) else ""
    state=registry.find_by_phone_pin(pin)
    if not state:
        failures.append(now)
        raise HTTPException(401,"Invalid or expired PIN")
    failures.clear()
    await disconnect_phone_clients(state,"A different phone paired with this PIN")
    return {"session_id":state.session_id,"phone_token":registry.issue_phone_token(state)}

@app.post("/api/sessions/{session_id}/phone-pin")
async def regenerate_phone_pin(session_id:str,authorization:str|None=Header(default=None)):
    """Generate a fresh TV pairing PIN and release any old phone pairing."""
    state=registry.get(session_id)
    if not state:
        raise HTTPException(404,"Session not found or expired")
    token=bearer(authorization)
    if not registry.authenticate(state,"tv",token):
        raise HTTPException(401,"Authenticated TV session required")
    pin=registry.rotate_phone_pin(state)
    await disconnect_phone_clients(state,"A new TV pairing PIN was generated")
    for peer,ws in tuple(state.clients.items()):
        if state.client_roles.get(peer)=="tv":
            await safe_send(ws,{"type":"pairing","pin":pin,"phone_url":"/controller","pin_expires_at":state.phone_pin_expires_at})
    return {"phone_pin":pin,"pin_expires_at":state.phone_pin_expires_at,"expires_at":state.expires_at}

@app.delete("/api/sessions/{session_id}")
async def revoke_session(session_id:str,x_api_key:str|None=Header(default=None)):
    if not api_key_ok(x_api_key):
        raise HTTPException(401,"Invalid API key")
    state=registry.get(session_id)
    if not state:
        raise HTTPException(404,"Session not found or expired")
    for ws in tuple(state.clients.values()):
        try:
            await ws.close(code=1008,reason="Session revoked")
        except Exception:
            pass
    if state.host:
        try:
            await state.host.close(code=1008,reason="Session revoked")
        except Exception:
            pass
    registry.remove(session_id)
    pin_failures.pop(session_id,None)
    return {"ok":True,"revoked":True}

def bearer(value):
    if not value:
        return ""
    scheme,_,token=value.partition(" ")
    return token if scheme.lower()=="bearer" else ""

@app.get("/api/sessions/{session_id}/metrics")
def metrics(session_id:str,authorization:str|None=Header(default=None)):
    state=registry.get(session_id)
    if not state:
        raise HTTPException(404,"Session not found")
    token=bearer(authorization)
    if not any(registry.authenticate(state,r,token) for r in ("host","tv","phone")):
        raise HTTPException(401,"Invalid token")
    return {"metrics":state.metrics,"clients":len(state.clients),"host_connected":state.host is not None}

@app.get("/api/ice")
def ice_config():
    servers=[{"urls":["stun:stun.l.google.com:19302"]}]
    urls=[x.strip() for x in os.getenv("CLOUDPC_TURN_URLS","").split(",") if x.strip()]
    secret=os.getenv("CLOUDPC_TURN_SECRET","")
    if urls and secret:
        username=f"{int(time.time())+max(300,min(86400,int(os.getenv('CLOUDPC_TURN_TTL','3600'))))}:cloudpc"
        credential=base64.b64encode(hmac.new(secret.encode(),username.encode(),hashlib.sha1).digest()).decode()
        servers.append({"urls":urls,"username":username,"credential":credential})
    return {"iceServers":servers}

def allowed_rate(key,limit=180):
    now=time.monotonic()
    q=rates[key]
    while q and now-q[0]>60:
        q.popleft()
    if len(q)>=limit:
        return False
    q.append(now)
    return True

async def safe_send(ws,payload):
    if ws:
        try:
            await ws.send_json(payload)
        except Exception:
            pass

@app.websocket("/ws/{session_id}/{role}")
async def session_socket(websocket:WebSocket,session_id:str,role:str):
    if role not in {"host","tv","phone"}:
        await websocket.close(code=1008)
        return
    origins={x.strip() for x in os.getenv("CLOUDPC_ALLOWED_ORIGINS","").split(",") if x.strip()}
    origin=websocket.headers.get("origin","")
    if role in {"tv","phone"} and (not origins or origin not in origins):
        await websocket.close(code=1008,reason="Browser origin not allowed")
        return
    if role=="host" and origin and origins and origin not in origins:
        await websocket.close(code=1008,reason="Origin not allowed")
        return
    await websocket.accept()
    state=registry.get(session_id)
    if not state:
        await websocket.close(code=1008,reason="Session expired")
        return
    try:
        raw=await websocket.receive_text()
        if len(raw)>2048:
            raise ValueError()
        auth=json.loads(raw)
        token=auth.get("token","") if isinstance(auth,dict) and auth.get("type")=="auth" else ""
    except Exception:
        await websocket.close(code=1008,reason="Authentication required")
        return
    if not isinstance(token,str) or not registry.authenticate(state,role,token):
        await websocket.close(code=1008,reason="Invalid session token")
        return
    peer=""
    if role=="host":
        if state.host:
            await websocket.close(code=1013,reason="Host already connected")
            return
        state.host=websocket
    else:
        peer=websocket.query_params.get("peer_id","")
        if not peer or len(peer)>64 or not all(c.isalnum() or c in "-_" for c in peer):
            await websocket.close(code=1008,reason="Invalid peer id")
            return
        if len(state.clients)>=4 or peer in state.clients:
            await websocket.close(code=1013,reason="Client limit")
            return
        state.clients[peer]=websocket
        state.client_roles[peer]=role
    state.last_seen=int(time.time())
    await websocket.send_json({
        "type":"connected","role":role,"session_id":session_id,
        "controller_connected":any(value=="phone" for value in state.client_roles.values()),
        "host_connected":state.host is not None,
    })
    if role=="host":
        for client_peer,client_ws in tuple(state.clients.items()):
            await safe_send(client_ws,{"type":"host_status","connected":True})
    else:
        await safe_send(state.host,{"type":"client_joined","peer_id":peer,"role":role})
        if role=="phone":
            for client_peer,client_ws in tuple(state.clients.items()):
                if state.client_roles.get(client_peer)=="tv":
                    await safe_send(client_ws,{"type":"controller_status","connected":True})
    key=f"{session_id}:{role}:{peer or 'host'}"
    try:
        while True:
            if state.expires_at<=int(time.time()):
                await websocket.close(code=1008,reason="Session expired")
                return
            raw=await websocket.receive_text()
            if len(raw.encode())>65536:
                await websocket.close(code=1009,reason="Message too large")
                return
            if not allowed_rate(key):
                await websocket.close(code=1008,reason="Rate limit")
                return
            try:
                payload=json.loads(raw)
            except json.JSONDecodeError:
                await websocket.close(code=1003,reason="Invalid JSON")
                return
            if not isinstance(payload,dict):
                continue
            if role=="host":
                if payload.get("type")=="deliver":
                    msg=payload.get("message")
                    target=state.clients.get(payload.get("peer_id"))
                    if isinstance(msg,dict) and len(json.dumps(msg))<60000:
                        await safe_send(target,{"type":"signal","message":msg,"peer_id":payload.get("peer_id")})
                elif payload.get("type")=="telemetry" and isinstance(payload.get("metrics"),dict):
                    state.metrics=payload["metrics"]
                    for client in tuple(state.clients.values()):
                        await safe_send(client,{"type":"telemetry","metrics":state.metrics})
            elif payload.get("type")=="peer_message":
                msg=payload.get("message")
                if isinstance(msg,dict) and msg.get("type") in {"offer","candidate","bye","client_metrics"} and len(json.dumps(msg))<60000:
                    if state.host is None and msg.get("type")=="offer":
                        await websocket.send_json({"type":"error","code":"host_offline","message":"Cloud PC host is offline"})
                    else:
                        await safe_send(state.host,{"type":"peer_message","peer_id":peer,"role":role,"message":msg})
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        rates.pop(key,None)
        if role=="host":
            if state.host is websocket:
                state.host=None
                for client_peer,client_ws in tuple(state.clients.items()):
                    await safe_send(client_ws,{"type":"host_status","connected":False})
        elif state.clients.get(peer) is websocket:
            state.clients.pop(peer,None)
            state.client_roles.pop(peer,None)
            await safe_send(state.host,{"type":"client_left","peer_id":peer,"role":role})
            if role=="phone" and not any(value=="phone" for value in state.client_roles.values()):
                for client_peer,client_ws in tuple(state.clients.items()):
                    if state.client_roles.get(client_peer)=="tv":
                        await safe_send(client_ws,{"type":"controller_status","connected":False})

@app.get("/",include_in_schema=False)
@app.get("/tv",include_in_schema=False)
def tv_page():
    return FileResponse(TV_PAGE,media_type="text/html")

@app.get("/phone",include_in_schema=False)
@app.get("/controller",include_in_schema=False)
def phone_page():
    return FileResponse(PHONE_PAGE,media_type="text/html")
