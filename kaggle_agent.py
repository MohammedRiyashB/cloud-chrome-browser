import asyncio
import json
import os
import time

import websockets

try:
    from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection, RTCSessionDescription
    WEBRTC_AVAILABLE = True
    WEBRTC_IMPORT_ERROR = ""
except ImportError as exc:
    RTCConfiguration = RTCIceServer = RTCPeerConnection = RTCSessionDescription = None
    WEBRTC_AVAILABLE = False
    WEBRTC_IMPORT_ERROR = str(exc)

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


def build_rtc_ice_servers(config):
    """Validate relay-provided ICE servers before passing them to aiortc."""
    defaults = [
        RTCIceServer(urls="stun:stun.l.google.com:19302"),
        RTCIceServer(urls="stun:stun.cloudflare.com:3478"),
    ]
    if not WEBRTC_AVAILABLE or not isinstance(config, list):
        return defaults
    servers = []
    for item in config[:8]:
        if not isinstance(item, dict):
            continue
        raw_urls = item.get("urls")
        urls = [raw_urls] if isinstance(raw_urls, str) else raw_urls
        if not isinstance(urls, list) or not urls or len(urls) > 8:
            continue
        urls = [
            url.strip() for url in urls
            if isinstance(url, str)
            and url.strip().lower().startswith(("stun:", "stuns:", "turn:", "turns:"))
        ]
        if not urls:
            continue
        needs_credentials = any(url.lower().startswith(("turn:", "turns:")) for url in urls)
        username = item.get("username")
        credential = item.get("credential")
        if needs_credentials and not (isinstance(username, str) and username and isinstance(credential, str) and credential):
            continue
        try:
            servers.append(RTCIceServer(
                urls=urls,
                username=username if isinstance(username, str) else None,
                credential=credential if isinstance(credential, str) else None,
            ))
        except (TypeError, ValueError):
            continue
    return servers or defaults


async def send_packet(ws, payload):
    async with SEND_LOCK:
        await ws.send(payload)


async def send_json(ws, payload):
    await send_packet(ws, json.dumps(payload, separators=(",", ":")))


async def h264_stream(ws, profile, audio_requested):
    audio_enabled = bool(audio_requested and session.audio_enabled)
    encoder = await NvencEncoder.start(
        width=profile["width"], height=profile["height"],
        fps=profile["fps"], audio_enabled=audio_enabled,
        display=session.display_name,
    )
    if encoder.capture_mode != "x11grab":
        await encoder.close()
        raise RuntimeError("Direct X11 capture is required; no image capture path is permitted.")
    await send_json(ws, {
        "type":"stream-config", "mode":"mse", "mime":encoder.mime,
        "encoder":"NVIDIA H.264 NVENC", "capture":"x11grab",
        "audio":encoder.audio_enabled, "bitrate":encoder.bitrate,
        "profile":profile["profile"]
    })
    try:
        async for chunk in encoder.read_chunks():
            await send_packet(ws, chunk)
        raise RuntimeError("FFmpeg H.264 output ended unexpectedly")
    finally:
        await encoder.close()


async def stream_session(ws, profile_name, video_mode, audio_mode):
    try:
        profile = server.configure_stream_profile(profile_name)
        print("[agent] selected profile:",profile,flush=True)
        if video_mode != "mse":
            raise RuntimeError("H.264-only mode enforced; image transport is disabled.")
        if not await nvenc_available():
            raise RuntimeError("NVIDIA H.264 NVENC hardware encode probe failed; CPU/software encoding is forbidden.")
        print("[GPU] NVIDIA NVENC hardware encoder verified.", flush=True)
        await session.start()
        try:
            await h264_stream(ws,profile,audio_mode)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print("[nvenc] H.264 failed; image fallback disabled:",str(exc)[:220],flush=True)
            raise RuntimeError("H.264 NVENC stream failed; image fallback is disabled.") from exc
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        print("[agent] browser/stream startup failed:",repr(exc)[:300],flush=True)
        try:
            await send_json(ws,{"type":"agent-error","message":"Browser/stream startup failed: "+str(exc)[:180]})
        except Exception:
            pass


async def run_session(ws):
    # Prepare the notebook-side runtime immediately after relay authentication.
    # This makes /healthz represent a usable Colab browser, not just an open socket.
    print("[agent] preparing Chromium, NVIDIA NVENC, audio and gamepad runtime...", flush=True)
    if not await nvenc_available():
        message = "NVIDIA H.264 NVENC preflight failed; select a Colab GPU runtime and restart this cell."
        await send_json(ws, {"type": "agent-error", "message": message})
        raise RuntimeError(message)

    await session.start()
    if not session.started:
        message = "Colab browser session did not reach the started state."
        await send_json(ws, {"type": "agent-error", "message": message})
        raise RuntimeError(message)

    gamepad_backend = "native-uinput" if session.native_gamepad is not None else "browser-gamepad"
    readiness = {
        "type": "agent-ready",
        "browser_started": bool(session.started),
        "audio_ready": bool(session.audio_enabled),
        "nvenc_ready": True,
        "gamepad_backend": gamepad_backend,
    }
    await send_json(ws, readiness)
    print(
        "[agent] runtime ready: browser=" + str(session.started)
        + "; audio=" + str(session.audio_enabled)
        + "; NVENC=True; gamepad=" + gamepad_backend,
        flush=True,
    )
    started = False
    stream_task = None
    profile_name = "720p60"
    video_mode = "mse"
    audio_mode = False
    active_pc = None
    peer_connections = set()
    input_lock = asyncio.Lock()
    pending_webrtc_packet = None
    webrtc_input_task = None

    async def apply_webrtc_gamepad(data, channel, owner_pc):
        if not started or owner_pc is not active_pc:
            return
        command = {
            "type": "command",
            "command": "gamepad",
            "connected": True,
            "axes": data.get("axes", []),
            "buttons": data.get("buttons", []),
        }
        async with input_lock:
            if started and owner_pc is active_pc:
                await session.command(command)
        if data.get("ack") is True and channel.readyState == "open":
            try:
                channel.send(json.dumps({
                    "type": "gamepad-ack",
                    "seq": data.get("seq"),
                    "client_ts": data.get("client_ts"),
                }, separators=(",", ":")))
            except Exception:
                pass

    async def flush_latest_webrtc_gamepad():
        nonlocal pending_webrtc_packet, webrtc_input_task
        try:
            while pending_webrtc_packet is not None:
                packet = pending_webrtc_packet
                pending_webrtc_packet = None
                data, channel, owner_pc = packet
                await apply_webrtc_gamepad(data, channel, owner_pc)
        finally:
            webrtc_input_task = None

    async def close_webrtc():
        nonlocal active_pc, pending_webrtc_packet
        pending_webrtc_packet = None
        pc = active_pc
        active_pc = None
        if pc is not None:
            peer_connections.discard(pc)
            try:
                await pc.close()
            except Exception:
                pass

    async def handle_webrtc_offer(signal, ice_server_config=None):
        nonlocal active_pc
        if not WEBRTC_AVAILABLE:
            await send_json(ws, {
                "type": "webrtc-status",
                "state": "unavailable",
                "message": "Install requirements-webrtc.txt in the notebook runtime.",
            })
            print("[webrtc] aiortc unavailable:", WEBRTC_IMPORT_ERROR[:180], flush=True)
            return
        if (
            not isinstance(signal, dict)
            or signal.get("type") != "offer"
            or not isinstance(signal.get("sdp"), str)
            or not signal["sdp"]
            or len(signal["sdp"]) > 65536
        ):
            return

        await close_webrtc()
        ice_servers = build_rtc_ice_servers(ice_server_config)
        print(
            "[webrtc] ICE server configuration:",
            len(ice_servers), "server(s); TURN:",
            any(
                any(url.lower().startswith(("turn:", "turns:")) for url in (
                    item if isinstance(item, list) else [item]
                ))
                for ice in ice_servers
                for item in [ice.urls]
            ),
            flush=True,
        )
        pc = RTCPeerConnection(
            configuration=RTCConfiguration(iceServers=ice_servers)
        )
        active_pc = pc
        peer_connections.add(pc)

        @pc.on("datachannel")
        def on_datachannel(channel):
            print("[webrtc] phone data channel received:", channel.label, flush=True)

            @channel.on("open")
            def on_channel_open():
                print("[webrtc] phone data channel OPEN", flush=True)

            @channel.on("message")
            def on_channel_message(raw):
                try:
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8")
                    data = json.loads(raw)
                except (UnicodeDecodeError, TypeError, ValueError):
                    return
                if isinstance(data, dict) and data.get("type") == "gamepad":
                    nonlocal pending_webrtc_packet, webrtc_input_task
                    pending_webrtc_packet = (data, channel, pc)
                    if webrtc_input_task is None or webrtc_input_task.done():
                        webrtc_input_task = asyncio.create_task(
                            flush_latest_webrtc_gamepad(),
                            name="webrtc-gamepad-latest-state",
                        )

        @pc.on("connectionstatechange")
        async def on_connection_state_change():
            nonlocal active_pc
            state = pc.connectionState
            print("[webrtc] peer connection state:", state, flush=True)
            try:
                await send_json(ws, {"type": "webrtc-status", "state": state})
            except Exception:
                pass
            if state in ("failed", "closed") and active_pc is pc:
                active_pc = None
                peer_connections.discard(pc)

        try:
            await pc.setRemoteDescription(
                RTCSessionDescription(sdp=signal["sdp"], type="offer")
            )
            answer = await pc.createAnswer()
            await pc.setLocalDescription(answer)
            local = pc.localDescription
            await send_json(ws, {
                "type": "webrtc-signal",
                "signal": {"type": local.type, "sdp": local.sdp},
            })
            await send_json(ws, {"type": "webrtc-status", "state": "answer-sent"})
            print("[webrtc] SDP answer sent to Render signalling relay", flush=True)
        except Exception as exc:
            print("[webrtc] offer negotiation failed:", repr(exc)[:220], flush=True)
            await send_json(ws, {
                "type": "webrtc-status",
                "state": "failed",
                "message": str(exc)[:160],
            })
            if active_pc is pc:
                active_pc = None
            peer_connections.discard(pc)
            await pc.close()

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
                if requested in ("720p30","720p60","1080p30","1080p60") and requested != profile_name:
                    previous_task = stream_task
                    stream_task = None
                    if previous_task is not None:
                        previous_task.cancel()
                        await asyncio.gather(previous_task,return_exceptions=True)
                    profile_name = requested
                    print("[agent] adaptive stream profile:",profile_name,flush=True)
                    stream_task = asyncio.create_task(
                        stream_session(ws,profile_name,video_mode,audio_mode),
                        name="cloud-chrome-stream",
                    )
                    stream_task.add_done_callback(stream_finished)
            elif kind == "stream-mode" and started:
                await send_json(ws, {"type":"agent-error","message":"H.264-only mode enforced; stream mode switching is disabled."})
            elif kind == "webrtc-signal":
                await handle_webrtc_offer(msg.get("signal"), msg.get("ice_servers"))
            elif kind == "webrtc-close":
                await close_webrtc()
                if started:
                    async with input_lock:
                        await session.command({
                            "type": "command", "command": "gamepad", "connected": False,
                            "axes": [0, 0, 0, 0], "buttons": [0] * 17,
                        })
            elif kind == "stop-stream":
                if stream_task:
                    previous_stream = stream_task
                    stream_task = None
                    if not previous_stream.done():
                        previous_stream.cancel()
                    await asyncio.gather(previous_stream,return_exceptions=True)
                started = False
                print(
                    "[agent] TV viewer disconnected; encoder stopped, Chromium/GeForce NOW session kept alive",
                    flush=True,
                )
            elif kind == "stop":
                if stream_task:
                    if not stream_task.done():
                        stream_task.cancel()
                    await asyncio.gather(stream_task,return_exceptions=True)
                    stream_task = None
                await session.close()
                started = False
            elif kind == "command" and started:
                if msg.get("command") == "gamepad":
                    async with input_lock:
                        result = await session.command(msg)
                else:
                    result = await session.command(msg)
                if msg.get("command") == "gamepad" and msg.get("ack"):
                    await send_json(ws,{
                        "type":"gamepad-ack",
                        "seq":msg.get("seq"),
                        "client_ts":msg.get("client_ts")
                    })
                if msg.get("command") not in ("gamepad","pointer","touch","keydown","keyup","text"):
                    await send_json(ws,{"type":"status","result":result})
    finally:
        heartbeat_task.cancel()
        await asyncio.gather(heartbeat_task,return_exceptions=True)
        if stream_task:
            stream_task.cancel()
            await asyncio.gather(stream_task,return_exceptions=True)
        if webrtc_input_task is not None and not webrtc_input_task.done():
            webrtc_input_task.cancel()
            await asyncio.gather(webrtc_input_task, return_exceptions=True)
        pending_webrtc_packet = None
        await close_webrtc()
        for pc in list(peer_connections):
            try:
                await pc.close()
            except Exception:
                pass
        peer_connections.clear()
        # A transient Render/WebSocket restart must not destroy the live
        # Chromium/GeForce NOW session. Explicit "stop" still closes it.
        # The next authenticated relay session can resume streaming immediately.


async def main():
    uri = RENDER_URL.replace("https://", "wss://").replace("http://", "ws://") + "/agent"
    delay = 2
    while True:
        connection_started = time.monotonic()
        try:
            async with websockets.connect(
                uri,
                max_size=32 * 1024 * 1024,
                max_queue=4,
                write_limit=256 * 1024,
                compression=None,
                ping_interval=10,
                ping_timeout=30,
                open_timeout=20,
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
                await run_session(ws)
                lived = time.monotonic() - connection_started
                if lived >= 60:
                    delay = 2
                else:
                    print(
                        "[relay] connection ended after " + str(round(lived, 1))
                        + "s; preserving browser session and retrying",
                        flush=True,
                    )
        except asyncio.CancelledError:
            raise
        except websockets.exceptions.ConnectionClosed as exc:
            lived = time.monotonic() - connection_started
            print(
                "[relay] WebSocket closed; code=" + str(exc.code)
                + "; reason=" + str(exc.reason or "none")[:120]
                + "; uptime=" + str(round(lived, 1)) + "s",
                flush=True,
            )
            if lived >= 60:
                delay = 2
        except Exception as exc:
            print("[relay] connection error:", type(exc).__name__ + ": " + str(exc)[:220], flush=True)
            if time.monotonic() - connection_started >= 60:
                delay = 2
        await asyncio.sleep(delay)
        delay = min(delay * 2, 30)


if __name__ == "__main__":
    asyncio.run(main())
