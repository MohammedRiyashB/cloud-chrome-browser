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


if __name__ == "__main__":
    unittest.main()
