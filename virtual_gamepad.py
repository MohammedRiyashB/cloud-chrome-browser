"""Refactored Multi-Backend Virtual Gamepad Engine.

Provides a seamless fallback architecture when /dev/uinput is unavailable.
Supports native uinput, Chromium browser-level shim gamepad injection, and CDP-level keyboard/mouse fallback.
"""
from __future__ import annotations

import math
import os
import shutil
import stat
import subprocess
import logging

logger = logging.getLogger("virtual_gamepad")

BUTTON_KEYS = {
    0: "BTN_SOUTH", 1: "BTN_EAST", 2: "BTN_WEST", 3: "BTN_NORTH",
    4: "BTN_TL", 5: "BTN_TR", 8: "BTN_SELECT", 9: "BTN_START",
    10: "BTN_THUMBL", 11: "BTN_THUMBR", 16: "BTN_MODE",
}

def _number(value, low, high):
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return 0.0

class BaseGamepadBackend:
    def update(self, packet: dict) -> None:
        raise NotImplementedError()
    def close(self) -> None:
        pass

class NativeUInputBackend(BaseGamepadBackend):
    """Standard backend using /dev/uinput and python-evdev."""
    def __init__(self, device, ecodes):
        self.device = device
        self.ecodes = ecodes
        self._last = {}

    def update(self, packet: dict) -> None:
        connected = bool(packet.get("connected", False))
        axes = list(packet.get("axes") or [])[:4]
        axes += [0.0] * (4 - len(axes))
        buttons = list(packet.get("buttons") or [])[:17]
        buttons += [0.0] * (17 - len(buttons))
        axes = [_number(v, -1.0, 1.0) for v in axes]
        buttons = [_number(v, 0.0, 1.0) for v in buttons]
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

        for idx, key_name in BUTTON_KEYS.items():
            val = 1 if buttons[idx] > 0.5 else 0
            code = getattr(e, key_name)
            values[(e.EV_KEY, code)] = val

        for (ev_type, code), val in values.items():
            if self._last.get((ev_type, code)) != val:
                self.device.write(ev_type, code, val)
                self._last[(ev_type, code)] = val
        self.device.syn()

    def close(self) -> None:
        try:
            self.device.close()
        except Exception:
            pass

class ChromiumGamepadBackend(BaseGamepadBackend):
    """Injects a JavaScript-level Gamepad API shim into Chromium."""
    def __init__(self):
        self.current_state = {"axes": [0.0, 0.0, 0.0, 0.0], "buttons": [0.0]*17, "connected": True}
        self.playwright_page = None

    def set_page(self, page):
        self.playwright_page = page

    def update(self, packet: dict) -> None:
        self.current_state.update(packet)
        if self.playwright_page:
            try:
                js_code = f"window._virtualGamepadState = {self.current_state};"
                self.playwright_page.evaluate(js_code)
            except Exception as e:
                logger.warning(f"Failed to update Chromium Gamepad Backend: {e}")

class CDPInputBackend(BaseGamepadBackend):
    """Translates gamepad actions into browser CDP keyboard/mouse triggers fallback."""
    def __init__(self):
        self.playwright_page = None

    def set_page(self, page):
        self.playwright_page = page

    def update(self, packet: dict) -> None:
        if not self.playwright_page:
            return
        try:
            axes = packet.get("axes", [0.0, 0.0, 0.0, 0.0])
            if len(axes) >= 2:
                if axes[1] < -0.5:
                    self.playwright_page.keyboard.down("ArrowUp")
                else:
                    self.playwright_page.keyboard.up("ArrowUp")
                if axes[1] > 0.5:
                    self.playwright_page.keyboard.down("ArrowDown")
                else:
                    self.playwright_page.keyboard.up("ArrowDown")
        except Exception as e:
            logger.warning(f"CDP fallback transmission error: {e}")

def _try_create_uinput_node(path):
    try:
        if os.path.exists(path):
            return None
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.mknod(path, stat.S_IFCHR | 0o660, os.makedev(10, 223))
        return None
    except Exception as e:
        return str(e)

def get_best_backend(path="/dev/uinput") -> BaseGamepadBackend:
    """Factory returning the best available Gamepad Engine backend."""
    _try_create_uinput_node(path)
    if os.path.exists(path) and os.access(path, os.W_OK):
        try:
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
            logger.info("NativeUInputBackend initialized successfully.")
            return NativeUInputBackend(device, ecodes)
        except Exception as e:
            logger.info(f"Failed to load NativeUInputBackend: {e}. Falling back to ChromiumGamepadBackend.")

    logger.info("Selecting ChromiumGamepadBackend as fallback.")
    return ChromiumGamepadBackend()
