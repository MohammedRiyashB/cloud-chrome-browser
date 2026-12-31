import unittest
from types import SimpleNamespace

from virtual_gamepad import NativeVirtualGamepad


class FakeUInput:
    def __init__(self):
        self.events = []
        self.syn_count = 0
        self.closed = False

    def write(self, event_type, code, value):
        self.events.append((event_type, code, value))

    def syn(self):
        self.syn_count += 1

    def close(self):
        self.closed = True


class NativeVirtualGamepadTests(unittest.TestCase):
    def setUp(self):
        names = [
            "EV_ABS", "EV_KEY",
            "ABS_X", "ABS_Y", "ABS_RX", "ABS_RY", "ABS_Z", "ABS_RZ",
            "ABS_HAT0X", "ABS_HAT0Y",
            "BTN_SOUTH", "BTN_EAST", "BTN_WEST", "BTN_NORTH",
            "BTN_TL", "BTN_TR", "BTN_SELECT", "BTN_START",
            "BTN_THUMBL", "BTN_THUMBR", "BTN_MODE",
        ]
        self.ecodes = SimpleNamespace(**{name: index + 1 for index, name in enumerate(names)})
        self.device = FakeUInput()
        self.pad = NativeVirtualGamepad(self.device, self.ecodes)

    def values(self):
        return {(event_type, code): value for event_type, code, value in self.device.events}

    def test_maps_four_sticks_analog_triggers_and_hat_dpad(self):
        buttons = [0.0] * 17
        buttons[6] = 0.6
        buttons[7] = 1.0
        buttons[12] = 1.0
        buttons[15] = 1.0
        buttons[0] = 1.0
        self.pad.update({
            "connected": True,
            "axes": [0.5, -0.5, 2.0, -2.0],
            "buttons": buttons,
        })
        values = self.values()
        e = self.ecodes
        self.assertEqual(values[(e.EV_ABS, e.ABS_X)], 16384)
        self.assertEqual(values[(e.EV_ABS, e.ABS_Y)], -16384)
        self.assertEqual(values[(e.EV_ABS, e.ABS_RX)], 32767)
        self.assertEqual(values[(e.EV_ABS, e.ABS_RY)], -32767)
        self.assertEqual(values[(e.EV_ABS, e.ABS_Z)], 153)
        self.assertEqual(values[(e.EV_ABS, e.ABS_RZ)], 255)
        self.assertEqual(values[(e.EV_ABS, e.ABS_HAT0X)], 1)
        self.assertEqual(values[(e.EV_ABS, e.ABS_HAT0Y)], -1)
        self.assertEqual(values[(e.EV_KEY, e.BTN_SOUTH)], 1)
        self.assertEqual(self.device.syn_count, 1)

    def test_disconnect_releases_every_control_and_close_removes_device(self):
        self.pad.update({
            "connected": True,
            "axes": [1, 1, 1, 1],
            "buttons": [1] * 17,
        })
        self.pad.update({"connected": False, "axes": [0] * 4, "buttons": [0] * 17})
        values = self.values()
        self.assertTrue(all(value == 0 for value in values.values()))
        self.assertEqual(self.device.syn_count, 2)
        self.pad.close()
        self.assertTrue(self.device.closed)

    def test_ignores_nan_and_infinite_input_values(self):
        self.pad.update({
            "connected": True,
            "axes": [float("nan"), float("inf"), -float("inf"), 0.1],
            "buttons": [float("nan")] * 17,
        })
        values = self.values()
        e = self.ecodes
        self.assertEqual(values[(e.EV_ABS, e.ABS_X)], 0)
        self.assertEqual(values[(e.EV_ABS, e.ABS_Y)], 0)
        self.assertEqual(values[(e.EV_ABS, e.ABS_RX)], 0)
        self.assertEqual(values[(e.EV_ABS, e.ABS_RY)], 3277)
        self.assertEqual(values[(e.EV_KEY, e.BTN_SOUTH)], 0)


if __name__ == "__main__":
    unittest.main()
