import os
import time
import unittest
from unittest.mock import patch

os.environ["RELAY_SECRET"] = "cloud-chrome-integration-relay-secret"
os.environ["BROWSER_PASSWORD"] = "cloud-chrome-integration-browser-password"
os.environ["AGENT_STALE_SECONDS"] = "30"

from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import relay_server


class RelayWebSocketIntegrationTests(unittest.TestCase):
    def test_gamepad_sanitizers_return_finite_standard_layout(self):
        axes = relay_server.clean_axis_values([0.5, -0.5, float("nan"), float("inf"), 0.9])
        self.assertEqual(axes, [0.5, -0.5, 0.0, 0.0])
        self.assertEqual(relay_server.clean_axis_values([0.25]), [0.25, 0.0, 0.0, 0.0])

        buttons = relay_server.clean_button_values([1.5, -0.5, 0.25, float("nan"), float("-inf")])
        self.assertEqual(buttons[:5], [1.0, 0.0, 0.25, 0.0, 0.0])
        self.assertEqual(len(buttons), 17)
        self.assertEqual(len(axes), 4)

    def test_turn_servers_are_published_only_with_complete_credentials(self):
        with patch.dict(os.environ, {
            "TURN_URLS": "turn:turn.example.test:3478?transport=udp,turns:turn.example.test:5349",
            "TURN_USERNAME": "ephemeral-user",
            "TURN_CREDENTIAL": "ephemeral-secret",
        }, clear=False):
            servers = relay_server.public_ice_servers()
            self.assertEqual(len(servers), 3)
            self.assertEqual(servers[2]["urls"], [
                "turn:turn.example.test:3478?transport=udp",
                "turns:turn.example.test:5349",
            ])
            self.assertEqual(servers[2]["username"], "ephemeral-user")
            self.assertEqual(servers[2]["credential"], "ephemeral-secret")
            self.assertTrue(relay_server.turn_is_configured())

        with patch.dict(os.environ, {
            "TURN_URLS": "turn:turn.example.test:3478",
            "TURN_URL": "",
            "TURN_USERNAME": "",
            "TURN_CREDENTIAL": "",
        }, clear=False):
            self.assertEqual(len(relay_server.public_ice_servers()), 2)
            self.assertFalse(relay_server.turn_is_configured())

    def test_pin_rate_limiter_counts_only_failed_attempts(self):
        ip = "pin-limit-unit-test"
        relay_server.pin_attempts.pop(ip, None)
        for _ in range(20):
            self.assertFalse(relay_server.pin_rate_limited(ip))
        self.assertEqual(relay_server.pin_attempts[ip], [])

        for _ in range(10):
            relay_server.record_pin_failure(ip)
        self.assertTrue(relay_server.pin_rate_limited(ip))
        relay_server.pin_attempts.pop(ip, None)

    def test_controller_rejects_and_rate_limits_invalid_pins(self):
        with TestClient(relay_server.app) as client:
            relay_server.pin_attempts.clear()
            for _ in range(10):
                with client.websocket_connect("/controller/ws") as phone:
                    phone.send_json({"pin": "000000"})
                    self.assertIn("Invalid or expired PIN", phone.receive_json()["message"])

            with client.websocket_connect("/controller/ws") as phone:
                phone.send_json({"pin": "000000"})
                self.assertIn("Too many PIN attempts", phone.receive_json()["message"])

    def test_tv_password_login_is_rate_limited(self):
        with TestClient(relay_server.app) as client:
            relay_server.browser_login_attempts.clear()
            for _ in range(10):
                with client.websocket_connect("/ws") as ws:
                    ws.send_json({"password": "wrong-password"})
                    self.assertIn("Incorrect access password", ws.receive_json()["message"])
            with client.websocket_connect("/ws") as ws:
                ws.send_json({"password": "wrong-password"})
                self.assertIn("Too many password attempts", ws.receive_json()["message"])

    def test_tv_disconnect_keeps_agent_session_ready_for_reconnect(self):
        with TestClient(relay_server.app) as client:
            with client.websocket_connect("/agent") as agent:
                agent.send_json({"secret": os.environ["RELAY_SECRET"]})
                self.assertEqual(agent.receive_json()["type"], "agent-authenticated")
                agent.send_json({"type": "agent-ready"})

                with client.websocket_connect("/ws") as first_tv:
                    first_tv.send_json({
                        "password": os.environ["BROWSER_PASSWORD"],
                        "profile": "720p60",
                        "videoMode": "mse",
                        "audioMode": False,
                    })
                    self.assertEqual(agent.receive_json()["type"], "start")
                    self.assertEqual(first_tv.receive_json()["type"], "pairing")
                    self.assertEqual(first_tv.receive_json()["type"], "progress")
                    first_tv.close(code=1000)

                stopped = agent.receive_json()
                self.assertEqual(stopped["type"], "stop-stream")

                with client.websocket_connect("/ws") as second_tv:
                    second_tv.send_json({
                        "password": os.environ["BROWSER_PASSWORD"],
                        "profile": "720p60",
                        "videoMode": "mse",
                        "audioMode": False,
                    })
                    resumed = agent.receive_json()
                    self.assertEqual(resumed["type"], "start")
                    self.assertEqual(resumed["profile"], "720p60")
                    self.assertEqual(second_tv.receive_json()["type"], "pairing")
                    self.assertEqual(second_tv.receive_json()["type"], "progress")
                    second_tv.close(code=1000)

                self.assertEqual(agent.receive_json()["type"], "stop-stream")

    def test_agent_tv_stream_duplicate_protection_and_disconnect_recovery(self):
        with TestClient(relay_server.app) as client:
            with client.websocket_connect("/agent") as agent:
                agent.send_json({"secret": os.environ["RELAY_SECRET"]})
                self.assertEqual(agent.receive_json()["type"], "agent-authenticated")

                # A second live notebook must not replace and close the active agent.
                with client.websocket_connect("/agent") as duplicate:
                    duplicate.send_json({"secret": os.environ["RELAY_SECRET"]})
                    rejected = duplicate.receive_json()
                    self.assertEqual(rejected["type"], "agent-error")
                    self.assertIn("already connected", rejected["message"])

                agent.send_json({"type": "agent-ready"})
                ready = False
                for _ in range(40):
                    ready = client.get("/healthz").json()["agent_ready"]
                    if ready:
                        break
                    time.sleep(0.05)
                self.assertTrue(ready, "Relay did not register the Agent ready signal")

                with client.websocket_connect("/ws") as tv:
                    tv.send_json({
                        "password": os.environ["BROWSER_PASSWORD"],
                        "profile": "720p60",
                        "videoMode": "mse",
                        "audioMode": False,
                    })

                    start = agent.receive_json()
                    self.assertEqual(start["type"], "start")
                    self.assertEqual(start["profile"], "720p60")

                    pairing = tv.receive_json()
                    progress = tv.receive_json()
                    self.assertEqual(pairing["type"], "pairing")
                    self.assertEqual(len(pairing["pin"]), 6)
                    self.assertEqual(progress["type"], "progress")

                    # Exercise the TV-connected physical Gamepad API -> relay -> agent path.
                    tv.send_json({
                        "type": "command",
                        "command": "gamepad",
                        "connected": True,
                        "axes": [0.75, -0.5, 0.25, -1.0, 0.9],
                        "buttons": [1.5, -0.5, 0.25],
                    })
                    tv_gamepad = agent.receive_json()
                    self.assertEqual(tv_gamepad["command"], "gamepad")
                    self.assertTrue(tv_gamepad["connected"])
                    self.assertEqual(tv_gamepad["axes"], [0.75, -0.5, 0.25, -1.0])
                    self.assertEqual(tv_gamepad["buttons"][:3], [1.0, 0.0, 0.25])
                    self.assertEqual(len(tv_gamepad["buttons"]), 17)

                    # Disconnecting the TV pad must release all controls.
                    tv.send_json({
                        "type": "command", "command": "gamepad", "connected": False,
                        "axes": [1.0] * 4, "buttons": [1.0] * 17,
                    })
                    tv_release = agent.receive_json()
                    self.assertFalse(tv_release["connected"])
                    self.assertEqual(tv_release["axes"], [0.0] * 4)
                    self.assertEqual(tv_release["buttons"], [0.0] * 17)

                    # Exercise the complete phone PIN -> relay -> agent gamepad path.
                    relay_server.pin_attempts.clear()
                    with client.websocket_connect("/controller/ws") as phone:
                        phone.send_json({"pin": pairing["pin"]})
                        connected_message = phone.receive_json()
                        self.assertEqual(connected_message["type"], "connected")
                        self.assertEqual(
                            connected_message["ice_servers"],
                            relay_server.public_ice_servers(),
                        )

                        connected_packet = agent.receive_json()
                        self.assertEqual(connected_packet["type"], "command")
                        self.assertEqual(connected_packet["command"], "gamepad")
                        self.assertTrue(connected_packet["connected"])
                        self.assertEqual(connected_packet["axes"], [0, 0, 0, 0])
                        self.assertEqual(connected_packet["buttons"], [0] * 17)
                        self.assertEqual(tv.receive_json()["type"], "controller-status")

                        phone.send_json({
                            "type": "webrtc-signal",
                            "signal": {"type": "offer", "sdp": "v=0\\r\\n"},
                        })
                        relayed_offer = agent.receive_json()
                        self.assertEqual(relayed_offer["type"], "webrtc-signal")
                        self.assertEqual(relayed_offer["signal"]["type"], "offer")
                        self.assertEqual(
                            relayed_offer["ice_servers"],
                            relay_server.public_ice_servers(),
                        )
                        agent.send_json({"type": "webrtc-status", "state": "connected"})
                        self.assertEqual(phone.receive_json()["type"], "webrtc-status")

                        phone.send_json({
                            "type": "gamepad",
                            "axes": [0.75, -0.5, 0.25, -1],
                            "buttons": [1, 0, 1, 0] + [0] * 13,
                            "seq": 12, "client_ts": 1234.5, "ack": True,
                        })
                        input_packet = agent.receive_json()
                        self.assertEqual(input_packet["command"], "gamepad")
                        self.assertEqual(input_packet["axes"], [0.75, -0.5, 0.25, -1])
                        self.assertEqual(input_packet["buttons"], [1, 0, 1, 0] + [0] * 13)
                        self.assertEqual(input_packet["seq"], 12)
                        self.assertEqual(input_packet["client_ts"], 1234.5)
                        self.assertTrue(input_packet["ack"])
                        agent.send_json({"type":"gamepad-ack","seq":12,"client_ts":1234.5})
                        input_ack = phone.receive_json()
                        self.assertEqual(input_ack["type"], "gamepad-ack")
                        self.assertEqual(input_ack["seq"], 12)
                        self.assertEqual(input_ack["client_ts"], 1234.5)

                        phone.close(code=1000)
                        disconnected_packet = agent.receive_json()
                        self.assertEqual(disconnected_packet["command"], "gamepad")
                        self.assertFalse(disconnected_packet["connected"])
                        self.assertEqual(tv.receive_json()["type"], "controller-status")

                    agent.send_json({
                        "type": "stream-config",
                        "mode": "mse",
                        "encoder": "integration-test",
                    })
                    stream_config = tv.receive_json()
                    self.assertEqual(stream_config["type"], "stream-config")
                    self.assertEqual(stream_config["mode"], "mse")

                    test_frame = b"\x00\x00\x00\x18ftypisomcloud-chrome-mp4-fragment"
                    agent.send_bytes(test_frame)
                    self.assertEqual(tv.receive_bytes(), test_frame)

                    # Agent disconnect must notify and close the TV session so
                    # the frontend's bounded reconnect logic can recover.
                    agent.close(code=1000)
                    disconnect_notice = tv.receive_json()
                    self.assertEqual(disconnect_notice["type"], "error")
                    self.assertIn("agent disconnected", disconnect_notice["message"].lower())
                    with self.assertRaises(WebSocketDisconnect):
                        tv.receive_json()

            state = client.get("/healthz").json()
            self.assertFalse(state["agent_connected"])
            self.assertFalse(state["viewer_connected"])


if __name__ == "__main__":
    unittest.main()
