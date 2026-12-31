import unittest
from unittest.mock import Mock

from cloudpc.vm_host.input import InputController, KEYCODES


PHONE_KEY_CODES = {
    "Escape", *(f"F{i}" for i in range(1, 13)),
    "PrintScreen", "ScrollLock", "Pause",
    "Backquote", *(f"Digit{i}" for i in range(10)), "Minus", "Equal", "Backspace",
    "Tab", *(f"Key{x}" for x in "QWERTYUIOP"),
    "BracketLeft", "BracketRight", "Backslash",
    "CapsLock", *(f"Key{x}" for x in "ASDFGHJKL"), "Semicolon", "Quote",
    "ShiftLeft", *(f"Key{x}" for x in "ZXCVBNM"),
    "Comma", "Period", "Slash", "ShiftRight",
    "ControlLeft", "MetaLeft", "AltLeft", "Space", "AltRight", "MetaRight",
    "ContextMenu", "ControlRight", "Enter", "Insert", "Home", "PageUp",
    "Delete", "End", "PageDown", "ArrowUp", "ArrowLeft", "ArrowDown", "ArrowRight",
    "NumLock", "NumpadDivide", "NumpadMultiply", "NumpadSubtract",
    *(f"Numpad{i}" for i in range(10)), "NumpadAdd", "NumpadEnter", "NumpadDecimal",
}


class InputTests(unittest.TestCase):
    def setUp(self):
        self.c = InputController("/unused")
        self.c.qmp = Mock()

    def test_every_visible_phone_key_has_a_qemu_mapping(self):
        self.assertEqual(PHONE_KEY_CODES - KEYCODES.keys(), set())

    def test_all_mapped_keys_emit_qmp_key_events(self):
        for code, qcode in KEYCODES.items():
            with self.subTest(code=code):
                self.c.qmp.reset_mock()
                self.c.handle({"type": "key", "action": "down", "code": code})
                self.c.qmp.execute.assert_called_once_with(
                    "input-send-event",
                    {
                        "events": [
                            {
                                "type": "key",
                                "data": {
                                    "down": True,
                                    "key": {"type": "qcode", "data": qcode},
                                },
                            }
                        ]
                    },
                )

    def test_unknown_key_is_rejected_instead_of_silently_ignored(self):
        with self.assertRaisesRegex(ValueError, "Unsupported keyboard code"):
            self.c.handle({"type": "key", "action": "down", "code": "UnmappedKey"})
        self.c.qmp.execute.assert_not_called()

    def test_release_sends_key_up_and_button_up(self):
        self.c.release({"ShiftLeft", "ControlRight"}, {"left", "right"})
        self.c.qmp.execute.assert_called_once_with(
            "input-send-event",
            {
                "events": [
                    {
                        "type": "key",
                        "data": {
                            "down": False,
                            "key": {"type": "qcode", "data": "ctrl_r"},
                        },
                    },
                    {
                        "type": "key",
                        "data": {
                            "down": False,
                            "key": {"type": "qcode", "data": "shift"},
                        },
                    },
                    {"type": "btn", "data": {"down": False, "button": "left"}},
                    {"type": "btn", "data": {"down": False, "button": "right"}},
                ]
            },
        )


    def test_right_hand_modifiers_use_distinct_qemu_qcodes(self):
        expected = {
            "ShiftRight": "shift_r",
            "ControlRight": "ctrl_r",
            "AltRight": "alt_r",
            "Backquote": "grave_accent",
        }
        for code, qcode in expected.items():
            with self.subTest(code=code):
                self.c.qmp.reset_mock()
                self.c.handle({"type": "key", "action": "down", "code": code})
                event = self.c.qmp.execute.call_args.args[1]["events"][0]
                self.assertEqual(event["data"]["key"]["data"], qcode)

    def test_release_ignores_unknown_and_wheel_buttons(self):
        self.c.release({"NotAKey"}, {"wheel-up"})
        self.c.qmp.execute.assert_not_called()

    def test_pointer_scaling(self):
        self.c.handle({"type": "pointer", "x": 0.5, "y": 1.0})
        self.c.qmp.execute.assert_called_once_with(
            "input-send-event",
            {
                "events": [
                    {"type": "abs", "data": {"axis": "x", "value": 16384}},
                    {"type": "abs", "data": {"axis": "y", "value": 32767}},
                ]
            },
        )

    def test_wheel_pulse(self):
        self.c.handle({"type": "wheel", "dx": 0, "dy": 120})
        self.c.qmp.execute.assert_called_once_with(
            "input-send-event",
            {
                "events": [
                    {"type": "btn", "data": {"down": True, "button": "wheel-down"}},
                    {"type": "btn", "data": {"down": False, "button": "wheel-down"}},
                ]
            },
        )


if __name__ == "__main__":
    unittest.main()
