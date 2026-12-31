"""Versioned binary phone-controller protocol for direct WebRTC data channels."""

from __future__ import annotations

import math
import struct
from typing import Any

VERSION = 2
ANALOG_PACKET = struct.Struct("!BIIhhhhBB")
BUTTON_PACKET = struct.Struct("!BIBB")
ACK_PACKET = struct.Struct("!BII")


def _unit_axis(value: int) -> float:
    return max(-1.0, min(1.0, value / 32767.0))


def decode_analog_packet(payload: Any) -> dict[str, Any] | None:
    """Decode 19-byte v2 analog state: seq, monotonic-ms, 4 axes, 2 triggers."""
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        return None
    if len(payload) != ANALOG_PACKET.size:
        return None
    try:
        version, seq, client_ts_ms, x, y, rx, ry, lt, rt = ANALOG_PACKET.unpack(payload)
    except struct.error:
        return None
    if version != VERSION:
        return None
    axes = [_unit_axis(value) for value in (x, y, rx, ry)]
    triggers = [lt / 255.0, rt / 255.0]
    if not all(math.isfinite(value) for value in axes + triggers):
        return None
    return {
        "seq": seq,
        "client_ts_ms": client_ts_ms,
        "axes": axes,
        "triggers": triggers,
    }


def decode_button_packet(payload: Any) -> dict[str, int] | None:
    """Decode 7-byte v2 reliable button edge; LT/RT remain on analog channel."""
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        return None
    if len(payload) != BUTTON_PACKET.size:
        return None
    try:
        version, seq, index, value = BUTTON_PACKET.unpack(payload)
    except struct.error:
        return None
    if version != VERSION or index >= 17 or index in (6, 7):
        return None
    return {"seq": seq, "index": index, "value": value}


def encode_ack(seq: int, client_ts_ms: int) -> bytes:
    """Encode a 9-byte acknowledgment on the analog DataChannel."""
    return ACK_PACKET.pack(VERSION, seq & 0xFFFFFFFF, client_ts_ms & 0xFFFFFFFF)


def sequence_is_newer(candidate: int, previous: int | None) -> bool:
    """Wrap-safe uint32 sequence comparison."""
    if previous is None:
        return True
    delta = (candidate - previous) & 0xFFFFFFFF
    return 0 < delta < 0x80000000
