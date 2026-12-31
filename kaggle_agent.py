import asyncio
import json
import os
import time

from controller_protocol import decode_analog_packet, decode_button_packet, encode_ack, sequence_is_newer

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
    """Build a STUN-only ICE list. TURN and relay candidates are intentionally disabled."""
    if not WEBRTC_AVAILABLE:
        return []
    urls = []
    for item in config[:8] if isinstance(config, list) else []:
        if not isinstance(item, dict):
            continue
        raw = item.get("urls")
        candidates = [raw] if isinstance(raw, str) else raw
        if not isinstance(candidates, list):
            continue
        for url in candidates:
            if isinstance(url, str) and url.strip().lower().startswith(("stun:", "stuns:")):
                if url.strip() not in urls:
                    urls.append(url.strip())
    if not urls:
        urls = ["stun:stun.l.google.com:19302", "stun:stun.cloudflare.com:3478"]
    return [RTCIceServer(urls=url) for url in urls]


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
    if not WEBRTC_AVAILABLE:
        message = "Direct WebRTC P2P is mandatory; install requirements-webrtc.txt and restart the notebook cell."
        await send_json(ws, {"type": "agent-error", "message": message})
        raise RuntimeError(message)

    print("[agent] preparing Chromium, NVIDIA NVENC, audio and browser Gamepad API runtime...", flush=True)
    if not await nvenc_available():
        message = "NVIDIA H.264 NVENC preflight failed; select a Colab GPU runtime and restart this cell."
        await send_json(ws, {"type": "agent-error", "message": message})
        raise RuntimeError(message)

    await session.start()
    if not session.started:
        message = "Colab browser session did not reach the started state."
        await send_json(ws, {"type": "agent-error", "message": message})
        raise RuntimeError(message)

    gamepad_backend = "browser-gamepad"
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
    input_state = {"axes": [0.0] * 4, "buttons": [0.0] * 17}
    pending_webrtc_state = None
    webrtc_input_task = None
    last_applied_state = None
    analog_packets_since_ack = 0

    def snapshot_input_state():
        return {
            "axes": list(input_state["axes"]),
            "buttons": list(input_state["buttons"]),
        }

    def reset_input_state():
        input_state["axes"] = [0.0] * 4
        input_state["buttons"] = [0.0] * 17

    def queue_latest_gamepad_state(owner_pc):
        nonlocal pending_webrtc_state, webrtc_input_task
        snapshot = snapshot_input_state()
        if snapshot == last_applied_state and pending_webrtc_state is None:
            return
        pending_webrtc_state = (snapshot, owner_pc)
        if webrtc_input_task is None or webrtc_input_task.done():
            webrtc_input_task = asyncio.create_task(
                flush_latest_gamepad_state(),
                name="webrtc-v2-latest-gamepad-state",
            )

    async def flush_latest_gamepad_state():
        nonlocal pending_webrtc_state, webrtc_input_task, last_applied_state
        try:
            while pending_webrtc_state is not None:
                snapshot, owner_pc = pending_webrtc_state
                pending_webrtc_state = None
                if not started or owner_pc is not active_pc or snapshot == last_applied_state:
                    continue
                async with input_lock:
                    if started and owner_pc is active_pc:
                        result = await session.command({
                            "type": "command",
                            "command": "gamepad",
                            "connected": True,
                            "axes": snapshot["axes"],
                            "buttons": snapshot["buttons"],
                        })
                        if result.get("ok"):
                            last_applied_state = snapshot
        finally:
            webrtc_input_task = None
            if pending_webrtc_state is not None and started:
                webrtc_input_task = asyncio.create_task(
                    flush_latest_gamepad_state(),
                    name="webrtc-v2-latest-gamepad-state",
                )

    async def release_browser_gamepad():
        nonlocal last_applied_state
        reset_input_state()
        last_applied_state = None
        if started:
            async with input_lock:
                await session.command({
                    "type": "command", "command": "gamepad", "connected": False,
                    "axes": [0.0] * 4, "buttons": [0.0] * 17,
                })

    async def close_webrtc():
        nonlocal active_pc, pending_webrtc_state
        pending_webrtc_state = None
        pc = active_pc
        active_pc = None
        await release_browser_gamepad()
        if pc is not None:
            peer_connections.discard(pc)
            try:
                await pc.close()
            except Exception:
                pass

    async def handle_webrtc_offer(signal, ice_server_config=None):
        nonlocal active_pc, pending_webrtc_state
        if not WEBRTC_AVAILABLE:
            await send_json(ws, {
                "type": "webrtc-status",
                "state": "unavailable",
                "message": "Direct WebRTC is required; WebSocket controller fallback is disabled.",
            })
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
        pending_webrtc_state = None
        ice_servers = build_rtc_ice_servers(ice_server_config)
        print(
            "[webrtc-v2] STUN-only direct P2P; TURN disabled; ICE servers:",
            len(ice_servers), flush=True,
        )
        pc = RTCPeerConnection(
            configuration=RTCConfiguration(iceServers=ice_servers)
        )
        active_pc = pc
        peer_connections.add(pc)
        last_analog_seq = None
        last_button_seq = None
        seen_channels = set()

        @pc.on("datachannel")
        def on_datachannel(channel):
            label = str(channel.label or "")
            if label not in ("cc-analog-v2", "cc-buttons-v2") or label in seen_channels:
                print("[webrtc-v2] rejected unexpected/duplicate data channel:", label[:48], flush=True)
                try:
                    channel.close()
                except Exception:
                    pass
                return
            seen_channels.add(label)
            print("[webrtc-v2] direct input channel received:", label, flush=True)

            @channel.on("open")
            def on_channel_open():
                print("[webrtc-v2] channel OPEN:", label, flush=True)
                if len(seen_channels) == 2:
                    asyncio.create_task(send_json(ws, {
                        "type": "webrtc-status",
                        "state": "connected",
                        "transport": "direct-p2p",
                        "channels": ["cc-analog-v2", "cc-buttons-v2"],
                        "turn_enabled": False,
                    }))

            @channel.on("message")
            def on_channel_message(raw):
                nonlocal last_analog_seq, last_button_seq, analog_packets_since_ack
                if active_pc is not pc or not started:
                    return
                if label == "cc-analog-v2":
                    data = decode_analog_packet(raw)
                    if data is None or not sequence_is_newer(data["seq"], last_analog_seq):
                        return
                    last_analog_seq = data["seq"]
                    input_state["axes"] = data["axes"]
                    input_state["buttons"][6] = data["triggers"][0]
                    input_state["buttons"][7] = data["triggers"][1]
                    queue_latest_gamepad_state(pc)
                    analog_packets_since_ack += 1
                    if analog_packets_since_ack >= 24 and channel.readyState == "open":
                        analog_packets_since_ack = 0
                        try:
                            channel.send(encode_ack(data["seq"], data["client_ts_ms"]))
                        except Exception:
                            pass
                else:
                    data = decode_button_packet(raw)
                    if data is None or not sequence_is_newer(data["seq"], last_button_seq):
                        return
                    last_button_seq = data["seq"]
                    input_state["buttons"][data["index"]] = data["value"] / 255.0
                    queue_latest_gamepad_state(pc)

        @pc.on("connectionstatechange")
        async def on_connection_state_change():
            nonlocal active_pc, pending_webrtc_state
            state = pc.connectionState
            print("[webrtc-v2] peer connection state:", state, flush=True)
            try:
                await send_json(ws, {
                    "type": "webrtc-status",
                    "state": state,
                    "transport": "direct-p2p",
                    "turn_enabled": False,
                })
            except Exception:
                pass
            if state in ("failed", "closed") and active_pc is pc:
                active_pc = None
                pending_webrtc_state = None
                peer_connections.discard(pc)
                await release_browser_gamepad()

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
            await send_json(ws, {
                "type": "webrtc-status",
                "state": "answer-sent",
                "transport": "direct-p2p",
                "turn_enabled": False,
            })
            print("[webrtc-v2] SDP answer sent through Render signalling only", flush=True)
        except Exception as exc:
            print("[webrtc-v2] offer negotiation failed:", repr(exc)[:220], flush=True)
            await send_json(ws, {
                "type": "webrtc-status",
                "state": "failed",
                "message": str(exc)[:160],
                "turn_enabled": False,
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
