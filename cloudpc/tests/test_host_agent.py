import asyncio
from collections import defaultdict, deque
import unittest
from unittest.mock import Mock

from cloudpc.host_agent import HostAgent


class FakePeerConnection:
    def __init__(self):
        self.closed = False

    async def close(self):
        self.closed = True


def make_agent():
    agent = HostAgent.__new__(HostAgent)
    agent.peers = {}
    agent.peer_roles = {}
    agent.closing_peers = set()
    agent.held_keys = defaultdict(set)
    agent.held_buttons = defaultdict(set)
    agent.event_rates = defaultdict(deque)
    agent.latest_pointer = {}
    agent.input_queue = asyncio.Queue()
    agent.input_lock = asyncio.Lock()
    agent.video_tracks = {}
    agent.audio_tracks = {}
    agent.input = Mock()
    return agent


class HostAgentInputTests(unittest.TestCase):
    def setUp(self):
        self.agent = make_agent()

    def test_phone_is_keyboard_only_and_tv_is_mouse_only(self):
        self.agent.peer_roles.update({"phone-1": "phone", "tv-1": "tv"})

        self.assertTrue(
            self.agent._accept_input(
                "phone-1", {"type": "key", "action": "down", "code": "KeyA"}
            )
        )
        self.assertTrue(
            self.agent._accept_input("phone-1", {"type": "text", "text": "hello"})
        )
        self.assertFalse(
            self.agent._accept_input(
                "phone-1", {"type": "pointer", "x": 0.5, "y": 0.5}
            )
        )
        self.assertFalse(
            self.agent._accept_input(
                "tv-1", {"type": "key", "action": "down", "code": "KeyA"}
            )
        )
        self.assertFalse(
            self.agent._accept_input("tv-1", {"type": "text", "text": "blocked"})
        )
        self.assertTrue(
            self.agent._accept_input(
                "tv-1", {"type": "button", "action": "down", "button": "left"}
            )
        )
        self.assertTrue(
            self.agent._accept_input("tv-1", {"type": "wheel", "dx": 0, "dy": 120})
        )

    def test_unregistered_or_closing_peers_cannot_send_input(self):
        event = {"type": "key", "action": "down", "code": "KeyA"}
        self.assertFalse(self.agent._accept_input("unknown", event))
        self.agent.peer_roles["phone-1"] = "phone"
        self.agent.closing_peers.add("phone-1")
        self.assertFalse(self.agent._accept_input("phone-1", event))

    def test_disconnect_releases_held_phone_modifiers(self):
        pc = FakePeerConnection()
        self.agent.peers["phone-1"] = pc
        self.agent.peer_roles["phone-1"] = "phone"
        self.agent.held_keys["phone-1"].update({"ShiftLeft", "ControlRight"})

        asyncio.run(self.agent.close_peer("phone-1"))

        self.agent.input.release.assert_called_once_with(
            {"ShiftLeft", "ControlRight"}, set()
        )
        self.assertTrue(pc.closed)
        self.assertNotIn("phone-1", self.agent.peers)
        self.assertNotIn("phone-1", self.agent.peer_roles)

    def test_disconnect_releases_held_tv_mouse_buttons(self):
        pc = FakePeerConnection()
        self.agent.peers["tv-1"] = pc
        self.agent.peer_roles["tv-1"] = "tv"
        self.agent.held_buttons["tv-1"].update({"left", "right"})

        asyncio.run(self.agent.close_peer("tv-1"))

        self.agent.input.release.assert_called_once_with(set(), {"left", "right"})
        self.assertTrue(pc.closed)
        self.assertNotIn("tv-1", self.agent.peers)


if __name__ == "__main__":
    unittest.main()
