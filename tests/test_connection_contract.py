import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ConnectionContractTests(unittest.TestCase):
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
        self.assertIn("mse_fallback_requested", source)
        self.assertIn("requesting in-place 720p30 JPEG fallback", source)
        self.assertNotIn('await frame_queue.put(message["bytes"])', source)

    def test_mse_backpressure_falls_back_to_tv_safe_jpeg_profile(self):
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        login = (ROOT / "login.html").read_text(encoding="utf-8")
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("MSE_FRAME_QUEUE_SIZE = 24", relay)
        self.assertIn("asyncio.Queue(maxsize=MSE_FRAME_QUEUE_SIZE)", relay)
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        self.assertIn('const wasMse = streamMode === "mse";', login)
        self.assertIn('Auto · Network adaptive (recommended)', login)
        self.assertIn("function monitorNetworkQuality()", login)
        self.assertIn("syncMseToLiveEdge()", login)
        self.assertIn("event.code === 1013 && !forceJpeg", login)
        self.assertIn('$("profile").value = "720p30";', login)
        self.assertIn('type:"stream-mode"', login)
        self.assertIn("fallbackPending", login)
        self.assertNotIn('ws.close(1013, "MSE playback fallback")', login)
        self.assertIn('message.get("type") == "stream-mode"', relay)
        self.assertIn('elif kind == "stream-mode" and started:', agent)
        self.assertIn("without restarting Chromium", agent)
        self.assertIn('"720p30":   (1280, 720, 30, 55)', server)
        self.assertIn('"720p30", "720p60"', relay)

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
            'videoMode:canMse && !forceJpeg ? "mse" : "jpeg"',
        ):
            self.assertIn(marker, source)

    def test_jpeg_frames_do_not_steal_focus_from_controls(self):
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
        self.assertIn("linked=false;resetControls();", source)

    def test_gamepad_api_object_identity_is_stable_between_polls(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        script = source.split('GAMEPAD_SCRIPT = r"""', 1)[1].split('"""', 1)[0]
        self.assertIn("state.gamepad = {", script)
        self.assertIn("const pad=state.gamepad;", script)
        self.assertIn("Array.from({length:17},makeButton)", script)
        self.assertIn('installGamepadGetter("getGamepads")', script)
        self.assertIn('installGamepadGetter("webkitGetGamepads")', script)
        self.assertNotIn("state.gamepad={", script)

    def test_gamepad_updates_all_browser_frames_concurrently(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        sync = source.split("    async def _apply_gamepad_page(self, page):", 1)[1].split(
            "\n    async def _cleanup_unlocked", 1
        )[0]
        self.assertIn("asyncio.gather(", sync)
        self.assertIn("*(self._apply_gamepad_frame(frame) for frame in frames)", sync)
        self.assertIn("return_exceptions=True", sync)

    def test_gfn_runs_in_a_chromeless_app_window_and_streams_page_only(self):
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        encoder = (ROOT / "nvenc_stream.py").read_text(encoding="utf-8")

        # A persistent context owns the --app window. A separate incognito
        # browser.new_context() would open the normal Chrome tab/address UI.
        self.assertIn("launch_persistent_context", server)
        self.assertIn('"--app=data:text/html,"', server)
        self.assertIn("existing_pages = self.context.pages", server)
        self.assertIn("refusing to open a normal Chrome window", server)
        self.assertNotIn("self.browser.new_context(", server)

        # The video stream must capture the web page, not the complete X11
        # desktop where Chromium's tab and address bars would be visible.
        self.assertIn('os.getenv("CAPTURE_MODE", "page")', encoder)
        self.assertIn('capture_preference in ("display", "x11", "x11grab")', encoder)

    def test_gamepad_packets_are_queued_during_startup_and_replayed(self):
        source = (ROOT / "server.py").read_text(encoding="utf-8")
        command = source.split("    async def command(self,message):", 1)[1].split(
            "\n    async def close", 1
        )[0]
        gamepad_handler = command.split(
            "        if not self.started or not self.page:", 1
        )[0]
        self.assertIn('if kind == "gamepad":', gamepad_handler)
        self.assertLess(
            gamepad_handler.index("self.gamepad_packet = packet"),
            gamepad_handler.index("if not self.started or not page:"),
        )
        self.assertIn(
            'return {"ok":True,"pending":True,"input":"gamepad"}',
            gamepad_handler,
        )

        startup = source.split("    async def start(self):", 1)[1].split(
            "\n    def _attach_page_diagnostics", 1
        )[0]
        self.assertLess(
            startup.index("self.started = True"),
            startup.index("await self._apply_gamepad_page(self.current)"),
        )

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
        self.assertIn('video_mode = "jpeg" if auth.get("videoMode") == "jpeg" else "mse"', relay)
        self.assertIn('videoMode:canMse && !forceJpeg ? "mse" : "jpeg"', login)

if __name__ == "__main__":
    unittest.main()
