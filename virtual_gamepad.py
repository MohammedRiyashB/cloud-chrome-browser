"""Optional native Linux Xbox gamepad backend.

When /dev/uinput is unavailable, BrowserSession installs its Gamepad API shim
inside Chromium. This module never fabricates a device node: a character device
must already be registered by the host kernel.
"""
from __future__ import annotations

import logging
import math
import os
import stat

logger = logging.getLogger("virtual_gamepad")

BUTTON_KEYS = {
    0: "BTN_SOUTH", 1: "BTN_EAST", 2: "BTN_WEST", 3: "BTN_NORTH",
    4: "BTN_TL", 5: "BTN_TR", 8: "BTN_SELECT", 9: "BTN_START",
    10: "BTN_THUMBL", 11: "BTN_THUMBR", 16: "BTN_MODE",
}


def _number(value, low, high):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    if not math.isfinite(number):
        return 0.0
    return max(low, min(high, number))


class BaseGamepadBackend:
    def update(self, packet: dict) -> None:
        raise NotImplementedError()

    def close(self) -> None:
        pass


class NativeUInputBackend(BaseGamepadBackend):
    """Emit a standard Xbox-compatible device through a real Linux uinput node."""

    def __init__(self, device, ecodes):
        self.device = device
        self.ecodes = ecodes
        self._last = {}

    def update(self, packet: dict) -> None:
        connected = packet.get("connected") is True
        axes = list(packet.get("axes") or [])[:4]
        axes += [0.0] * (4 - len(axes))
        buttons = list(packet.get("buttons") or [])[:17]
        buttons += [0.0] * (17 - len(buttons))
        axes = [_number(value, -1.0, 1.0) for value in axes]
        buttons = [_number(value, 0.0, 1.0) for value in buttons]
        if not connected:
            axes = [0.0] * 4
            buttons = [0.0] * 17

        e = self.ecodes
        values = {
            (e.EV_ABS, e.ABS_X): int(round(axes[0] * 32767)),
            (e.EV_ABS, e.ABS_Y): int(round(axes[1] * 32767)),
            (e.EV_ABS, e.ABS_RX): int(round(axes[2] * 32767)),
            (e.EV_ABS, e.ABS_RY): int(round(axes[3] * 32767)),
            (e.EV_ABS, e.ABS_Z): int(round(buttons[6] * 255)),
            (e.EV_ABS, e.ABS_RZ): int(round(buttons[7] * 255)),
            (e.EV_ABS, e.ABS_HAT0X): 1 if buttons[15] > 0.5 else (-1 if buttons[14] > 0.5 else 0),
            (e.EV_ABS, e.ABS_HAT0Y): 1 if buttons[13] > 0.5 else (-1 if buttons[12] > 0.5 else 0),
        }
        for index, key_name in BUTTON_KEYS.items():
            values[(e.EV_KEY, getattr(e, key_name))] = 1 if buttons[index] > 0.5 else 0

        for (event_type, code), value in values.items():
            if self._last.get((event_type, code)) != value:
                self.device.write(event_type, code, value)
                self._last[(event_type, code)] = value
        self.device.syn()

    def close(self) -> None:
        try:
            self.update({"connected": False, "axes": [0.0] * 4, "buttons": [0.0] * 17})
        except Exception:
            pass
        try:
            self.device.close()
        except Exception:
            pass


NativeVirtualGamepad = NativeUInputBackend


def get_best_backend(path: str = "/dev/uinput") -> NativeUInputBackend | None:
    """Return a native backend only when the host exposes a real writable uinput node.

    None means BrowserSession must use its in-Chromium Gamepad API bridge.
    Deliberately do not call mknod: a device node without kernel uinput support
    is not a virtual gamepad and may hide the actual container limitation.
    """
    try:
        info = os.stat(path)
        if not stat.S_ISCHR(info.st_mode):
            logger.info("uinput path exists but is not a character device; using Chromium Gamepad API shim.")
            return None
        if not os.access(path, os.W_OK):
            logger.info("uinput character device is not writable; using Chromium Gamepad API shim.")
            return None

        from evdev import AbsInfo, UInput, ecodes

        key_codes = [getattr(ecodes, name) for name in BUTTON_KEYS.values()]
        abs_codes = [
            (ecodes.ABS_X, AbsInfo(0, -32768, 32767, 0, 0, 0)),
            (ecodes.ABS_Y, AbsInfo(0, -32768, 32767, 0, 0, 0)),
            (ecodes.ABS_RX, AbsInfo(0, -32768, 32767, 0, 0, 0)),
            (ecodes.ABS_RY, AbsInfo(0, -32768, 32767, 0, 0, 0)),
            (ecodes.ABS_Z, AbsInfo(0, 0, 255, 0, 0, 0)),
            (ecodes.ABS_RZ, AbsInfo(0, 0, 255, 0, 0, 0)),
            (ecodes.ABS_HAT0X, AbsInfo(0, -1, 1, 0, 0, 0)),
            (ecodes.ABS_HAT0Y, AbsInfo(0, -1, 1, 0, 0, 0)),
        ]
        device = UInput(
            {ecodes.EV_KEY: key_codes, ecodes.EV_ABS: abs_codes},
            name="Microsoft X-Box 360 pad",
            vendor=0x045E,
            product=0x028E,
            version=0x0114,
            bustype=ecodes.BUS_USB,
            phys="cloud-chrome/gamepad0",
            devnode=path,
        )
        logger.info("Native uinput Xbox-compatible device initialized.")
        return NativeUInputBackend(device, ecodes)
    except FileNotFoundError:
        logger.info("No /dev/uinput device; BrowserSession will use the Chromium Gamepad API shim.")
    except PermissionError as exc:
        logger.info("No permission to use uinput (%s); BrowserSession will use the Chromium Gamepad API shim.", exc)
    except Exception as exc:
        logger.info("Native uinput unavailable (%s); BrowserSession will use the Chromium Gamepad API shim.", exc)
    return None
