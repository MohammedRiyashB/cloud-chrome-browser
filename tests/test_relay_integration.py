import os
import time
import unittest

os.environ["RELAY_SECRET"] = "cloud-chrome-integration-relay-secret"
os.environ["BROWSER_PASSWORD"] = "cloud-chrome-integration-browser-password"
os.environ["AGENT_STALE_SECONDS"] = "30"

from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import relay_server


class RelayWebSocketIntegrationTests(unittest.TestCase):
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
                        "videoMode": "jpeg",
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

                    agent.send_json({
                        "type": "stream-config",
                        "mode": "jpeg",
                        "encoder": "integration-test",
                    })
                    stream_config = tv.receive_json()
                    self.assertEqual(stream_config["type"], "stream-config")

                    test_frame = b"\xff\xd8cloud-chrome-test-frame\xff\xd9"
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
