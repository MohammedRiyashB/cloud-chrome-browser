"""QMP mouse/keyboard injection and clipboard text into the isolated VM display."""
from __future__ import annotations

import os
import subprocess
from typing import Any, Iterable

from .qmp import QMPClient


# Browser KeyboardEvent.code -> QEMU QKeyCode name.
# Keep this in sync with every data-code emitted by cloudpc/web/phone/index.html.
KEYCODES = {
    **{f"Key{letter}": letter.lower() for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"},
    **{f"Digit{digit}": digit for digit in "0123456789"},
    "Backquote": "grave_accent",
    "Minus": "minus",
    "Equal": "equal",
    "BracketLeft": "bracket_left",
    "BracketRight": "bracket_right",
    "Backslash": "backslash",
    "Semicolon": "semicolon",
    "Quote": "apostrophe",
    "Comma": "comma",
    "Period": "dot",
    "Slash": "slash",
    "Enter": "ret",
    "NumpadEnter": "kp_enter",
    "Escape": "esc",
    "Backspace": "backspace",
    "Tab": "tab",
    "Space": "spc",
    "ArrowUp": "up",
    "ArrowDown": "down",
    "ArrowLeft": "left",
    "ArrowRight": "right",
    "Home": "home",
    "End": "end",
    "PageUp": "pgup",
    "PageDown": "pgdn",
    "Delete": "delete",
    "Insert": "insert",
    "ShiftLeft": "shift",
    "ShiftRight": "shift_r",
    "ControlLeft": "ctrl",
    "ControlRight": "ctrl_r",
    "AltLeft": "alt",
    "AltRight": "alt_r",
    "MetaLeft": "meta_l",
    "MetaRight": "meta_r",
    "CapsLock": "caps_lock",
    "PrintScreen": "print",
    "ScrollLock": "scroll_lock",
    "Pause": "pause",
    "ContextMenu": "menu",
    "NumLock": "num_lock",
    "NumpadDivide": "kp_divide",
    "NumpadMultiply": "kp_multiply",
    "NumpadSubtract": "kp_subtract",
    "NumpadAdd": "kp_add",
    "NumpadDecimal": "kp_decimal",
    **{f"F{i}": f"f{i}" for i in range(1, 13)},
    **{f"Numpad{i}": f"kp_{i}" for i in range(10)},
}

WHEEL = {
    "up": "wheel-up",
    "down": "wheel-down",
    "left": "wheel-left",
    "right": "wheel-right",
}


class InputController:
    def __init__(self, qmp_socket: str, display: str = ":99"):
        self.qmp = QMPClient(qmp_socket)
        self.display = display

    def handle(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        if kind == "key":
            code = event.get("code", "")
            qcode = KEYCODES.get(code)
            if qcode is None:
                # Never silently drop a key that the phone believes was sent.
                raise ValueError(f"Unsupported keyboard code: {code!r}")
            self.qmp.execute(
                "input-send-event",
                {
                    "events": [
                        {
                            "type": "key",
                            "data": {
                                "down": event["action"] == "down",
                                "key": {"type": "qcode", "data": qcode},
                            },
                        }
                    ]
                },
            )
        elif kind == "pointer":
            x = round(event["x"] * 32767)
            y = round(event["y"] * 32767)
            self.qmp.execute(
                "input-send-event",
                {
                    "events": [
                        {"type": "abs", "data": {"axis": "x", "value": x}},
                        {"type": "abs", "data": {"axis": "y", "value": y}},
                    ]
                },
            )
        elif kind == "button":
            self.qmp.execute(
                "input-send-event",
                {
                    "events": [
                        {
                            "type": "btn",
                            "data": {
                                "down": event["action"] == "down",
                                "button": event["button"],
                            },
                        }
                    ]
                },
            )
        elif kind == "wheel":
            moves = []
            if event["dy"]:
                moves.append(
                    (
                        "down" if event["dy"] > 0 else "up",
                        min(12, max(1, round(abs(event["dy"]) / 100))),
                    )
                )
            if event["dx"]:
                moves.append(
                    (
                        "right" if event["dx"] > 0 else "left",
                        min(12, max(1, round(abs(event["dx"]) / 100))),
                    )
                )
            for direction, count in moves:
                for _ in range(count):
                    button = WHEEL[direction]
                    self.qmp.execute(
                        "input-send-event",
                        {
                            "events": [
                                {"type": "btn", "data": {"down": True, "button": button}},
                                {"type": "btn", "data": {"down": False, "button": button}},
                            ]
                        },
                    )
        elif kind == "text":
            text = event.get("text", "")
            if not isinstance(text, str) or len(text) > 4096:
                return
            env = os.environ.copy()
            env["DISPLAY"] = self.display
            try:
                ids = subprocess.run(
                    ["xdotool", "search", "--onlyvisible", "--class", "qemu"],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=2,
                ).stdout.split()
                if ids:
                    subprocess.run(
                        ["xdotool", "windowactivate", "--sync", ids[-1]],
                        env=env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=2,
                    )
                subprocess.run(
                    ["xdotool", "type", "--clearmodifiers", "--delay", "0", "--", text],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                )
            except (OSError, subprocess.SubprocessError):
                pass
        else:
            raise ValueError(f"Unsupported input event type: {kind!r}")

    def release(self, key_codes: Iterable[str], buttons: Iterable[str]) -> None:
        """Release every tracked key and mouse button still held by one peer."""
        events = []
        for code in sorted(set(key_codes)):
            qcode = KEYCODES.get(code)
            if qcode is not None:
                events.append(
                    {
                        "type": "key",
                        "data": {
                            "down": False,
                            "key": {"type": "qcode", "data": qcode},
                        },
                    }
                )
        for button in sorted(set(buttons)):
            if button in {"left", "middle", "right"}:
                events.append(
                    {"type": "btn", "data": {"down": False, "button": button}}
                )
        if events:
            self.qmp.execute("input-send-event", {"events": events})
