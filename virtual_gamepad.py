"""Create a Linux virtual Xbox 360-compatible gamepad with uinput.

The device is visible to evdev consumers (including Chromium) as a real local
controller. If /dev/uinput or python-evdev is unavailable, callers can fall
back to the browser Gamepad API bridge.
"""
from __future__ import annotations

import math
import os
import shutil
import stat
import subprocess


BUTTON_KEYS = {
    0: "BTN_SOUTH", 1: "BTN_EAST", 2: "BTN_WEST", 3: "BTN_NORTH",
    4: "BTN_TL", 5: "BTN_TR", 8: "BTN_SELECT", 9: "BTN_START",
    10: "BTN_THUMBL", 11: "BTN_THUMBR", 16: "BTN_MODE",
}
STICK_AXES = ("ABS_X", "ABS_Y", "ABS_RX", "ABS_RY")


def _number(value, low, high):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(number):
        return 0.0
    return max(low, min(high, number))


class NativeVirtualGamepad:
    """One persistent Linux uinput Xbox-style controller."""

    def __init__(self, device, ecodes):
        self.device = device
        self.ecodes = ecodes
        self._last = {}

    def update(self, packet):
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
            # Xbox evdev trigger axes are independent analog values.
            (e.EV_ABS, e.ABS_Z): int(round(buttons[6] * 255)),
            (e.EV_ABS, e.ABS_RZ): int(round(buttons[7] * 255)),
            # Hat switches: -1 left/up, 0 neutral, +1 right/down.
            (e.EV_ABS, e.ABS_HAT0X): int(buttons[15] > 0.5) - int(buttons[14] > 0.5),
            (e.EV_ABS, e.ABS_HAT0Y): int(buttons[13] > 0.5) - int(buttons[12] > 0.5),
        }
        for index, key_name in BUTTON_KEYS.items():
            code = getattr(e, key_name)
            values[(e.EV_KEY, code)] = int(buttons[index] > 0.5)

        changed = False
        for (event_type, code), value in values.items():
            key = (event_type, code)
            if self._last.get(key) != value:
                self.device.write(event_type, code, value)
                self._last[key] = value
                changed = True
        if changed:
            self.device.syn()

    def close(self):
        try:
            self.update({"connected": False, "axes": [0] * 4, "buttons": [0] * 17})
        finally:
            self.device.close()


def _uinput_kernel_registered():
    """Check the kernel's uinput misc device without assuming a module file exists."""
    try:
        with open("/proc/misc", "r", encoding="utf-8") as source:
            if any(line.split()[-1:] == ["uinput"] for line in source if line.split()):
                return True
    except OSError:
        pass
    return os.path.exists("/sys/module/uinput")


def _try_create_uinput_node(path):
    """Create the conventional char node only after the kernel registered uinput."""
    if path != "/dev/uinput" or os.path.exists(path):
        return None
    if getattr(os, "geteuid", lambda: 1)() != 0:
        return "not running as root; cannot create /dev/uinput"
    if not _uinput_kernel_registered():
        return "the running kernel does not register the uinput device"
    try:
        os.mknod(path, stat.S_IFCHR | 0o600, os.makedev(10, 223))
        os.chmod(path, 0o600)
        return None
    except OSError as exc:
        return f"kernel uinput is registered but its device node could not be created: {exc}"


def create_virtual_gamepad():
    """Return (device, reason), attempting kernel activation only when permitted."""
    path = os.getenv("UINPUT_DEVICE", "/dev/uinput")
    modprobe_detail = ""
    if not os.path.exists(path) and path == "/dev/uinput" and getattr(os, "geteuid", lambda: 1)() == 0:
        modprobe = shutil.which("modprobe")
        if modprobe:
            try:
                result = subprocess.run(
                    [modprobe, "uinput"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                if result.returncode != 0:
                    modprobe_detail = (result.stderr or result.stdout or "").strip()
            except (OSError, subprocess.SubprocessError) as exc:
                modprobe_detail = str(exc)
        else:
            modprobe_detail = "modprobe executable is not installed"
        node_error = _try_create_uinput_node(path)
        if node_error:
            modprobe_detail = (modprobe_detail + "; " + node_error).strip("; ")
    if not os.path.exists(path):
        reason = f"{path} is missing; the notebook kernel must expose the uinput module/device"
        if modprobe_detail:
            reason += "; " + modprobe_detail[:220]
        return None, reason
    if not os.access(path, os.W_OK):
        return None, f"{path} exists but is not writable by the notebook process"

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
        return NativeVirtualGamepad(device, ecodes), "native Linux uinput Xbox 360-compatible device created"
    except Exception as exc:
        return None, f"native uinput unavailable: {type(exc).__name__}: {str(exc)[:180]}"
