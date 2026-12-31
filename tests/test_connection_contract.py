import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ConnectionContractTests(unittest.TestCase):
    def test_browser_and_encoder_are_nvidia_only(self):
        gpu = (ROOT / "gpu_runtime.py").read_text(encoding="utf-8")
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        self.assertIn("probe_nvidia_egl()", server)
        self.assertIn("NVIDIA-only rendering is required", gpu)
        self.assertIn('"EGL_PLATFORM"] = "surfaceless"', gpu)
        self.assertIn('"--enable-gpu"', gpu)
        self.assertIn('"--disable-software-rasterizer"', gpu)
        self.assertIn('SystemInfo.getInfo', server)
        self.assertNotIn("ALLOW_SOFTWARE_GPU_FALLBACK", gpu + server)
        self.assertNotIn("ALLOW_UNSAFE_SWIFTSHADER", gpu + server)
        self.assertLess(
            agent.index("if not await nvenc_available():"),
            agent.index("await session.start()"),
        )

    def test_python_sources_compile(self):
        for path in ROOT.glob("*.py"):
            source = path.read_text(encoding="utf-8")
            compile(source, str(path), "exec")

    def test_agent_sender_is_serialized_without_recursion(self):
        source = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        sender = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "send_packet"
        )
        calls = [
            node.func for node in ast.walk(sender)
            if isinstance(node, ast.Call)
        ]
        self.assertFalse(
            any(isinstance(fn, ast.Name) and fn.id == "send_packet" for fn in calls),
            "send_packet must call the websocket once, not recurse into itself",
        )
        self.assertTrue(
            any(
                isinstance(fn, ast.Attribute)
                and fn.attr == "send"
                and isinstance(fn.value, ast.Name)
                and fn.value.id == "ws"
                for fn in calls
            ),
            "send_packet must send through the websocket",
        )

    def test_agent_waits_for_relay_auth_ack(self):
        source = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        self.assertIn("await asyncio.wait_for(ws.recv(), timeout=12)", source)
        self.assertIn('ack.get("type") != "agent-authenticated"', source)

    def test_relay_reconnect_keeps_browser_alive_and_uses_stable_keepalive(self):
        source = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        cleanup = source.split("    finally:\n        heartbeat_task.cancel()", 1)[1].split(
            "\n\n\nasync def main():", 1
        )[0]
        self.assertNotIn("await session.close()", cleanup)
        self.assertIn('elif kind == "stop":', source)
        self.assertIn("ping_interval=10", source)
        self.assertIn("ping_timeout=30", source)
        self.assertIn("max_queue=4", source)
        self.assertIn("websockets.exceptions.ConnectionClosed", source)
        self.assertIn("connection ended after", source)

    def test_audio_uses_private_authenticated_local_pulse_socket(self):
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        encoder = (ROOT / "nvenc_stream.py").read_text(encoding="utf-8")
        self.assertIn('PULSE_SOCKET = "/tmp/cloud-chrome-pulse.sock"', server)
        self.assertIn("auth-anonymous=1", server)
        self.assertIn('env["PULSE_SERVER"] = "unix:" + PULSE_SOCKET', server)
        self.assertIn('env["PULSE_SERVER"] = "unix:/tmp/cloud-chrome-pulse.sock"', encoder)
        self.assertNotIn('unix:/run/pulse/native', server + encoder)

    def test_full_hd_audio_upgrade_keeps_gamepad_sources_untouched(self):
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        encoder = (ROOT / "nvenc_stream.py").read_text(encoding="utf-8")
        viewer = (ROOT / "login.html").read_text(encoding="utf-8")
        controller = (ROOT / "controller.html").read_text(encoding="utf-8")
        padshim = (ROOT / "third_party/padshim/cloud-chrome-shim.js").read_text(encoding="utf-8")
        self.assertIn('"--daemonize=no"', server)
        self.assertIn('"--load=module-null-sink sink_name=cloudsink', server)
        self.assertIn('"cloudsink.monitor" in sources_result.stdout', server)
        self.assertIn('bitrate = 12_000_000 if fps >= 50 else 7_000_000', encoder)
        self.assertIn('"-preset","p4","-tune","ull"', encoder)
        self.assertIn('"-b:a","192k","-ar","48000","-ac","2"', encoder)
        self.assertIn('activeProfile = autoQuality ? "1080p60"', viewer)
        self.assertIn('Auto HD · 1080p60 → 720p60 fallback', viewer)
        # The working phone controller and PadShim implementation must remain unchanged.
        self.assertIn('ordered:false,maxRetransmits:0', controller)
        self.assertIn('Navigator.prototype.getGamepads', padshim)

    def test_relay_processes_control_messages_without_a_viewer(self):
        source = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        marker = "# Control/status messages must be processed even before a TV viewer connects."
        self.assertIn(marker, source)
        start = source.index(marker)
        handler = source[start:source.index('\n@app.websocket("/ws")', start)]
        self.assertIn('elif message.get("text") is not None:', handler)
        self.assertLess(
            handler.index('if message.get("bytes") is not None:'),
            handler.index('elif message.get("text") is not None:'),
        )
        self.assertIn("agent_ready.set()", handler)

    def test_relay_rejects_competing_live_agents_and_reclaims_stale_ones(self):
        source = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        self.assertIn("AGENT_STALE_SECONDS", source)
        self.assertIn("Another Cloud Chrome agent is already connected", source)
        self.assertIn("agent_last_seen = time.monotonic()", source)


    def test_tv_power_disconnect_preserves_browser_and_suppresses_clipboard_prompt(self):
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn('{"type": "stop-stream"}', relay)
        self.assertIn('{"type":"stop-stream"}', relay)
        self.assertIn('elif kind == "stop-stream":', agent)
        stop_stream = agent.split('elif kind == "stop-stream":', 1)[1].split(
            'elif kind == "stop":', 1
        )[0]
        self.assertNotIn("await session.close()", stop_stream)
        self.assertIn(
            'grant_permissions(\n                        ["clipboard-read", "clipboard-write"],\n                        origin="https://play.geforcenow.com"',
            server,
        )
        self.assertIn("_schedule_latest_gamepad_sync", server)
        self.assertIn('"queued": True', server)

    def test_web_rtc_gamepad_uses_latest_state_and_turn_fallback(self):
        controller = (ROOT / "controller.html").read_text(encoding="utf-8")
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        for marker in (
            "ordered:false,maxRetransmits:0",
            "const RTC_BUFFER_LIMIT = 8192",
            "rtcConnected",
            "channel.bufferedAmountLowThreshold = 2048",
            'if (result === "deferred") dirty = true',
            "rtcChannel.bufferedAmount <= RTC_BUFFER_LIMIT",
            "startWebRTC(socket,m.ice_servers)",
        ):
            self.assertIn(marker, controller)
        self.assertIn('"ice_servers": public_ice_servers()', relay)
        self.assertIn("def public_ice_servers():", relay)
        self.assertIn("def turn_is_configured():", relay)
        self.assertIn("def build_rtc_ice_servers(config):", agent)
        self.assertIn("pending_webrtc_packet", agent)
        self.assertIn("flush_latest_webrtc_gamepad", agent)

    def test_adaptive_hd_profiles_keep_full_hd_render_and_nvenc_scaling(self):
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        encoder = (ROOT / "nvenc_stream.py").read_text(encoding="utf-8")
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        viewer = (ROOT / "login.html").read_text(encoding="utf-8")
        for marker in (
            '"720p30":  (1280, 720, 30)',
            '"720p60":  (1280, 720, 60)',
            '"1080p30": (1920, 1080, 30)',
            '"1080p60": (1920, 1080, 60)',
            "RENDER_WIDTH = 1920",
            "RENDER_HEIGHT = 1080",
            "str(RENDER_WIDTH)+\"x\"+str(RENDER_HEIGHT)+\"x24\"",
        ):
            self.assertIn(marker, server)
        self.assertIn("CAPTURE_WIDTH = 1920", encoder)
        self.assertIn("CAPTURE_HEIGHT = 1080", encoder)
        self.assertIn("scale={width}:{height}:flags=fast_bilinear,format=yuv420p", encoder)
        self.assertIn('requested in ("720p30","720p60","1080p30","1080p60")', agent)
        self.assertIn('if requested in ("720p30", "720p60", "1080p30", "1080p60")', relay)
        self.assertIn('const AUTO_PROFILES = ["720p30", "720p60", "1080p60"]', viewer)
        self.assertIn("getVideoPlaybackQuality", viewer)
        self.assertIn('value="1080p60"', viewer)

    def test_browser_start_failure_runs_partial_resource_cleanup(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("async def _cleanup_unlocked(self):", source)
        self.assertIn("except BaseException:", source)
        self.assertIn("await self._cleanup_unlocked()", source)
        self.assertIn("await process.wait()", source)

    def test_relay_notifies_and_releases_viewer_after_agent_disconnect(self):
        source = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        self.assertIn("if lost_current_agent:", source)
        self.assertIn('"type": "error"', source)
        self.assertIn('current_viewer.close(code=1013', source)

    def test_frontend_reconnect_is_bounded_and_ignores_stale_sockets(self):
        source = (ROOT / "login.html").read_text(encoding="utf-8")
        self.assertIn("const socket = new WebSocket", source)
        self.assertIn("if (ws !== socket) return", source)
        self.assertIn("[1006, 1011, 1012, 1013]", source)
        self.assertIn("Math.min(retryDelay * 2, 10000)", source)
        self.assertIn("}, 120000);", source)
        self.assertIn('socket.close(1013, "Cloud browser startup timed out")', source)


    def test_deployed_inline_scripts_have_closing_tags(self):
        for name in ("login.html", "controller.html"):
            source = (ROOT / name).read_text(encoding="utf-8").lower()
            self.assertEqual(
                source.count("<script"),
                source.count("</script"),
                f"{name} has an unclosed inline script",
            )

    def test_virtual_gamepad_lab_uses_touch_controls_and_standard_relay_contract(self):
        page = (ROOT / "gamepad-test.html").read_text(encoding="utf-8")
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        for marker in (
            'id="left-stick" data-axis="0"',
            'id="right-stick" data-axis="2"',
            'id="fa" data-control="A"',
            'id="fb" data-control="B"',
            'id="fx" data-control="X"',
            'id="fy" data-control="Y"',
            'id="lt" data-control="LT"',
            'id="rt" data-control="RT"',
            'id="du" data-control="DPAD_UP"',
            'id="dr" data-control="DPAD_RIGHT"',
            'id="guide" data-control="GUIDE"',
            'type:"gamepad"',
            '"/controller/ws"',
            'pointerdown',
            'pointermove',
            'pointerup',
            'Local touchscreen test',
        ):
            self.assertIn(marker, page)
        self.assertIn('message.get("type") == "gamepad"', relay)
        self.assertIn('await send_agent(packet)', relay)
        self.assertIn("COPY gamepad-test.html /app/gamepad-test.html", dockerfile)
        self.assertIn('@app.get("/gamepad-test")', relay)
        self.assertNotIn("Connect your USB controller", page)

    def test_agent_resets_started_state_after_stream_task_finishes(self):
        source = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        self.assertIn("def stream_finished(task):", source)
        self.assertIn("stream_task.add_done_callback(stream_finished)", source)
        self.assertIn('elif kind == "quality" and started:', source)
        self.assertIn('"type":"gamepad-ack"', source)

    def test_slow_mse_viewer_does_not_block_agent_receive_loop(self):
        source = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        self.assertIn('frame_queue.put_nowait(message["bytes"])', source)
        self.assertIn("TV stream could not keep up; reconnect", source)
        self.assertIn("slow_mse_viewer_close_pending", source)
        self.assertIn("alternate transports are disabled", source)
        self.assertNotIn("requesting in-place 720p30 JPEG fallback", source)
        self.assertNotIn('await frame_queue.put(message["bytes"])', source)

    def test_mse_backpressure_fails_closed_without_image_fallback(self):
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        login = (ROOT / "login.html").read_text(encoding="utf-8")
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        encoder = (ROOT / "nvenc_stream.py").read_text(encoding="utf-8")
        self.assertIn("MSE_FRAME_QUEUE_SIZE = 24", relay)
        self.assertIn("asyncio.Queue(maxsize=MSE_FRAME_QUEUE_SIZE)", relay)
        self.assertIn('stream_mode = "mse"', relay)
        self.assertIn('if payload.get("mode") != "mse":', relay)
        self.assertIn('videoMode:"mse"', login)
        self.assertNotIn("jpeg", login.lower())
        self.assertNotIn("jpeg", relay.lower())
        self.assertNotIn("jpeg", agent.lower())
        self.assertNotIn("write_jpeg", encoder)
        self.assertIn('os.getenv("CAPTURE_MODE", "x11grab")', encoder)
        self.assertIn("x11grab", encoder)
        self.assertIn("x11grab", server)
        self.assertIn("function monitorNetworkQuality()", login)
        self.assertIn("syncMseToLiveEdge()", login)
        self.assertIn("event.code === 1013", login)
        self.assertIn("stepAutoProfile(-1)", login)
        self.assertIn('const AUTO_PROFILES = ["720p30", "720p60", "1080p60"]', login)
        self.assertIn('message.get("type") == "stream-mode"', relay)
        self.assertIn('elif kind == "stream-mode" and started:', agent)
        self.assertIn("H.264-only mode enforced", agent)
        self.assertNotIn("Page.startScreencast", server)
        self.assertNotIn('type="jpeg"', server)


    def test_relay_rejection_stops_duplicate_agent_retry_loop(self):
        source = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        self.assertIn('if ack.get("type") == "agent-error":', source)
        self.assertIn("Relay rejected this agent; stopping retries:", source)

    def test_login_page_restores_complete_pointer_keyboard_and_wheel_handlers(self):
        source = (ROOT / "login.html").read_text(encoding="utf-8")
        for marker in (
            'screen.addEventListener("pointerup"',
            'screen.addEventListener("pointercancel"',
            'screen.addEventListener("wheel"',
            'window.addEventListener("keydown"',
            'window.addEventListener("keyup"',
            'window.addEventListener("beforeunload"',
            'videoMode:"mse"',
        ):
            self.assertIn(marker, source)

    def test_first_h264_frame_does_not_steal_focus_from_controls(self):
        source = (ROOT / "login.html").read_text(encoding="utf-8")
        self.assertIn("const wasReady = ready;", source)
        self.assertIn("if (!wasReady) activeScreen().focus({preventScroll:true});", source)

    def test_controller_ignores_callbacks_from_replaced_sockets(self):
        source = (ROOT / "controller.html").read_text(encoding="utf-8")
        self.assertIn("const socket=new WebSocket", source)
        self.assertIn("if(ws!==socket)return;", source)
        self.assertIn("socket.onclose=()=>", source)

    def test_agent_stop_always_closes_browser_after_stream_failure(self):
        source = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        self.assertIn('elif kind == "stop":', source)
        self.assertNotIn('elif kind == "stop" and started:', source)

    def test_browser_login_attempts_are_rate_limited(self):
        source = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        self.assertIn("def browser_login_blocked(ip):", source)
        self.assertIn("def record_browser_login_failure(ip):", source)
        self.assertIn("Too many password attempts. Wait one minute and try again.", source)

    def test_render_image_uses_relay_only_dependencies(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        relay_requirements = (ROOT / "requirements-relay.txt").read_text(encoding="utf-8")
        self.assertIn("requirements-relay.txt", dockerfile)
        self.assertIn("fastapi==", relay_requirements)
        self.assertIn("uvicorn[standard]==", relay_requirements)
        self.assertIn("websockets==", relay_requirements)
        for browser_only in ("playwright", "aiortc", "numpy", "Pillow"):
            self.assertNotIn(browser_only.lower(), relay_requirements.lower())



    def test_controller_resets_visual_and_pointer_state_after_disconnect(self):
        source = (ROOT / "controller.html").read_text(encoding="utf-8")
        self.assertIn("function resetControls(){", source)
        self.assertIn('document.querySelectorAll("[data-button]").forEach(el => el.classList.remove("down"))', source)
        self.assertIn("stickResetters.forEach(reset => reset())", source)
        self.assertIn("stickResetters.push(center)", source)
        self.assertIn("linked=false;closeRTC();resetControls();", source)

    def test_tv_physical_gamepad_uses_the_production_login_page_and_relay(self):
        login = (ROOT / "login.html").read_text(encoding="utf-8")
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        for marker in (
            "navigator.getGamepads",
            "function pollTvGamepad()",
            'cmd("gamepad",{connected:true,axes,buttons})',
            'cmd("gamepad", {',
            "gamepaddisconnected",
            "tvGamepadConnected",
        ):
            self.assertIn(marker, login)
        self.assertIn('controllerLinked = false;', login)
        self.assertIn('await send_agent(forwarded)', relay)
        self.assertIn('message.get("command") == "gamepad"', relay)
        self.assertIn("COPY login.html /app/login.html", dockerfile)
        self.assertIn("COPY controller.html /app/controller.html", dockerfile)
        self.assertNotIn("COPY viewer.html", dockerfile)

    def test_relay_gamepad_sanitizers_are_finite_and_standard_width(self):
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        self.assertIn("math.isfinite(number)", relay)
        self.assertIn("values[:4]", relay)
        self.assertIn("values[:17]", relay)
        self.assertIn("return result + [0.0] * (4 - len(result))", relay)
        self.assertIn("return result + [0.0] * (17 - len(result))", relay)

    def test_agent_gamepad_sanitizer_is_finite_and_fixed_width(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("def clean_gamepad_values(values, count, low, high):", source)
        self.assertIn("math.isfinite(number)", source)
        self.assertIn('message.get("connected") is True', source)
        self.assertIn('"buttons": [0.0] * 17', source)

    def test_gamepad_api_object_identity_is_stable_between_polls(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        script = (ROOT / "third_party" / "padshim" / "cloud-chrome-shim.js").read_text(encoding="utf-8")
        self.assertIn('PADSHIM_SCRIPT_PATH = os.path.join(BASE_DIR, "third_party", "padshim", "cloud-chrome-shim.js")', source)
        self.assertIn("const buildPad = () =>", script)
        self.assertIn("const cloudInput = { connected: false", script)
        self.assertIn("id: FAKE_ID, index: 0, connected: true, mapping: 'standard'", script)
        self.assertIn("let padSig = '', padTs = performance.now();", script)


    def test_gfn_uses_direct_x11_h264_capture_only(self):
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        encoder = (ROOT / "nvenc_stream.py").read_text(encoding="utf-8")
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        self.assertIn("launch_persistent_context", server)
        self.assertIn('"--app=data:text/html,"', server)
        self.assertIn("existing_pages = self.context.pages", server)
        self.assertIn("refusing to open a normal Chrome window", server)
        self.assertNotIn("self.browser.new_context(", server)
        self.assertIn('os.getenv("CAPTURE_MODE", "x11grab")', encoder)
        self.assertIn('capture_preference not in ("display", "x11", "x11grab")', encoder)
        self.assertIn('"-f","x11grab"', encoder)
        self.assertNotIn("Page.startScreencast", server)
        self.assertNotIn("write_jpeg", encoder)
        self.assertNotIn("jpeg_stream", agent)


    def test_gamepad_packets_route_to_native_device_or_browser_shim(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        command = source.split("    async def command(self,message):", 1)[1].split(
            "\n    async def close", 1
        )[0]
        handler = command.split('        if kind == "gamepad":', 1)[1].split(
            "\n\n        if not self.started or not self.page:", 1
        )[0]
        self.assertIn("self.gamepad_packet = packet", handler)
        self.assertIn("self.native_gamepad.update(packet)", handler)
        self.assertIn('"input": "native-uinput"', handler)
        self.assertIn('"input": "browser-gamepad"', handler)
        self.assertIn("asyncio.gather(", source)
        startup = source.split("    async def start(self):", 1)[1].split(
            "\n    def _attach_page_diagnostics", 1
        )[0]
        self.assertIn("self.native_gamepad = get_best_backend()", startup)
        self.assertIn("browser Gamepad API shim", startup)
        self.assertLess(
            startup.index("self.native_gamepad = get_best_backend()"),
            startup.index("launch_persistent_context("),
        )
        self.assertLess(
            startup.index('await self.context.add_init_script(script=GAMEPAD_SCRIPT)'),
            startup.index("await self.current.goto(start_url"),
        )
        self.assertLess(
            startup.index("self.started = True"),
            startup.index("await self._apply_gamepad_page(self.current)"),
        )


    def test_browser_frame_sync_requires_installed_gamepad_api(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("window.__cloudGamepadStatus?.()", source)
        self.assertIn("s&&s.apiInstalled", source)

    def test_padshim_style_gamepad_api_has_stable_xbox_surface_and_events(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        script = (ROOT / "third_party" / "padshim" / "cloud-chrome-shim.js").read_text(encoding="utf-8")
        for marker in (
            "window.__cloudSetGamepad",
            "window.__cloudGamepadStatus",
            "gamepadconnected",
            "gamepaddisconnected",
            "Navigator.prototype.getGamepads = function ()",
            "mapping: 'standard'",
            "const FAKE_ID = 'Xbox 360 Controller",
            "Vendor: 045e Product: 028e",
            "const mkT = (v) => ({ pressed: v > 0.05, touched: v > 0.02, value: v });",
            "cloudInput.connected ? cloudInput.axes.slice()",
            "cloudInput.buttons.map",
            "let slot = 1",
        ):
            self.assertIn(marker, script)
        self.assertIn("GAMEPAD_SCRIPT = padshim_file.read()", source)
        self.assertNotIn("window._virtualGamepadState", source)
        self.assertNotIn("gamepad_reason", source)

    def test_controller_supports_simultaneous_dpad_pointers_and_button_touches(self):
        source = (ROOT / "controller.html").read_text(encoding="utf-8")
        self.assertIn("const dpadPointers = new Map();", source)
        self.assertIn("const pointers = new Map();", source)
        self.assertIn("const refreshDpad = () =>", source)
        self.assertIn("pointercancel", source)

    def test_uinput_gamepad_exposes_standard_xbox_axes_buttons_and_triggers(self):
        device = (ROOT / "virtual_gamepad.py").read_text(encoding="utf-8")
        controller = (ROOT / "controller.html").read_text(encoding="utf-8")
        self.assertIn('name="Microsoft X-Box 360 pad"', device)
        self.assertIn("ecodes.ABS_HAT0X", device)
        self.assertIn("ecodes.ABS_HAT0Y", device)
        self.assertIn("ecodes.ABS_Z", device)
        self.assertIn("ecodes.ABS_RZ", device)
        self.assertIn("UInput(", device)
        self.assertIn("function triggerPressure(event)", controller)
        self.assertIn("length <= 0.035", controller)
        self.assertIn("const scaled =", controller)

    def test_chromium_sandbox_is_disabled_only_for_root(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn('if getattr(os, "geteuid", lambda: 1)() == 0:', source)
        self.assertIn('args.insert(0, "--no-sandbox")', source)
        self.assertIn("Chromium sandbox remains enabled for non-root execution.", source)

    def test_release_metadata_is_present_and_matches_tag(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version, r"^v[0-9]+\.[0-9]+\.[0-9]+$")
        notes = ROOT / "docs" / "releases" / f"{version}.md"
        self.assertTrue(notes.is_file())
        workflow = (ROOT / ".github" / "workflows" / "publish-release.yml").read_text(encoding="utf-8")
        manifest = ROOT / f"release-trigger-{version}.txt"
        if manifest.is_file():
            self.assertIn("Target commit:", manifest.read_text(encoding="utf-8"))
        for marker in (
            "release/v*.*.*",
            "contents: write",
            "actions: write",
            "scripts/release_target.py",
            "merge-base --is-ancestor",
            "git rev-parse",
            "Refusing to move immutable tag",
            "actions/attest@",
            "gh release upload",
            "gh workflow run publish-ghcr.yml",
        ):
            self.assertIn(marker, workflow)

    def test_external_workflow_actions_are_pinned_to_commit_shas(self):
        workflow_dir = ROOT / ".github" / "workflows"
        for workflow_path in workflow_dir.glob("*.yml"):
            source = workflow_path.read_text(encoding="utf-8")
            for line in source.splitlines():
                if "uses:" not in line:
                    continue
                action = line.split("uses:", 1)[1].strip().split()[0]
                if action.startswith("./") or action.startswith("docker://"):
                    continue
                self.assertRegex(
                    action,
                    r"^[^@]+@[0-9a-f]{40}$",
                    msg=f"{workflow_path.name} contains an unpinned action: {action}",
                )


    def test_h264_mse_is_the_default_stream_transport(self):
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        login = (ROOT / "login.html").read_text(encoding="utf-8")
        self.assertIn('video_mode = "mse"', agent)
        self.assertIn('video_mode = msg.get("videoMode","mse")', agent)
        self.assertIn('stream_mode = "mse"', relay)
        self.assertIn('video_mode = "mse"', relay)
        self.assertNotIn('video_mode = "jpeg"', relay)
        self.assertIn('videoMode:"mse"', login)
        self.assertNotIn('videoMode:"jpeg"', login)


    def test_native_x11_mouse_input_supports_chromium_password_bubbles(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("def _x11_mouse(self, action, x, y, button=1):", source)
        self.assertIn('shutil.which("xdotool")', source)
        self.assertIn('"mousemove", "--sync"', source)
        self.assertIn('"click", "--clearmodifiers"', source)
        self.assertIn('self._x11_mouse("click",x,y,x11_button)', source)
        self.assertIn('if not self._x11_mouse(action,x,y,x11_button):', source)

    def test_dual_virtual_gamepad_lab_matches_apk_reference_and_render_logs(self):
        page = (ROOT / "gamepad-test.html").read_text(encoding="utf-8")
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        audit = (ROOT / "docs" / "GFN_GAMEPAD_AUDIT.md").read_text(encoding="utf-8")
        for marker in (
            'data-mode="our"',
            'data-mode="gfn"',
            'data-mode="compare"',
            'id="gamepadMenu"',
            'id="select" data-control="SELECT"',
            'id="start" data-control="START"',
            'id="native-menu" data-control="MENU"',
            'id="left-stick" data-axis="0"',
            'id="right-stick" data-axis="2"',
            'A:{index:0,code:96}',
            'MENU:{index:16,code:82}',
            'GUIDE:{index:16,code:600}',
            'deadzoneStick(raw[0],raw[1],.10,axis===0?1:.90)',
            '/gamepad-test/ws',
            'GFN_KEY_EVENT',
            'GFN_MOTION_EVENT',
            'GFN_START_LONG_HOLD',
            'androidAction',
            'touchAreaExtra:.1',
            'profileStickThreshold:.15',
            'triggerThreshold:.9',
            'wireEvents:sources.gfn.wireEvents',
            'if(!events.length)return;',
            'SESSION_READY',
            'MODE_SELECTED',
            '["our","gfn"].forEach(source=>sendTelemetryBatch(source,[]))',
        ):
            self.assertIn(marker, page)
        self.assertIn('@app.websocket("/gamepad-test/ws")', relay)
        self.assertIn('[gamepad-lab] ', relay)
        self.assertIn('gamepad_lab_bounded_int', relay)
        self.assertIn('message.get("type") != "batch"', relay)
        self.assertIn('res/layout/controller_flex_layout.xml', audit)
        self.assertIn('A | 96 | 0', audit)
        self.assertIn('sendGamepadEvent(GamepadEvent)', audit)
        self.assertIn('does not inject proprietary NVIDIA JNI events', audit)

    def test_phone_gamepad_prefers_webrtc_datachannel_with_authenticated_ws_fallback(self):
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        controller = (ROOT / "controller.html").read_text(encoding="utf-8")
        webrtc_requirements = (ROOT / "requirements-webrtc.txt").read_text(encoding="utf-8")

        self.assertIn('kind in ("webrtc-signal", "webrtc-status")', relay)
        self.assertIn('message.get("type") == "webrtc-signal"', relay)
        self.assertIn('await send_agent({"type": "webrtc-close"})', relay)
        self.assertIn("RTCPeerConnection", agent)
        self.assertIn('channel.on("message")', agent)
        self.assertIn("await pc.setRemoteDescription(", agent)
        self.assertIn("await pc.setLocalDescription(answer)", agent)
        self.assertIn("async with input_lock:", agent)
        self.assertIn("aiortc==1.18.1", webrtc_requirements)
        self.assertIn("new RTCPeerConnection", controller)
        self.assertIn('createDataChannel("gamepad"', controller)
        self.assertIn("sendInput(", controller)
        self.assertIn("WS BACKUP ACTIVE", controller)
        self.assertIn('type:"webrtc-signal"', controller)


if __name__ == "__main__":
    unittest.main()

