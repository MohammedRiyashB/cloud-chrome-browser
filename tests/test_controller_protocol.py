import unittest

from controller_protocol import (
    ACK_PACKET,
    ANALOG_PACKET,
    BUTTON_PACKET,
    VERSION,
    decode_analog_packet,
    decode_button_packet,
    encode_ack,
    sequence_is_newer,
)


class ControllerProtocolTests(unittest.TestCase):
    def test_decodes_binary_analog_snapshot(self):
        packet = ANALOG_PACKET.pack(
            VERSION, 42, 123456, 32767, -32768, 16384, 0, 255, 128
        )
        decoded = decode_analog_packet(packet)
        self.assertIsNotNone(decoded)
        self.assertEqual(decoded["seq"], 42)
        self.assertEqual(decoded["client_ts_ms"], 123456)
        self.assertEqual(decoded["axes"], [1.0, -1.0, 16384 / 32767, 0.0])
        self.assertEqual(decoded["triggers"], [1.0, 128 / 255])

    def test_rejects_bad_analog_packet_length_and_version(self):
        self.assertIsNone(decode_analog_packet(b"\x02"))
        bad_version = ANALOG_PACKET.pack(
            VERSION + 1, 1, 2, 0, 0, 0, 0, 0, 0
        )
        self.assertIsNone(decode_analog_packet(bad_version))

    def test_decodes_reliable_button_edges(self):
        packet = BUTTON_PACKET.pack(VERSION, 99, 0, 255)
        self.assertEqual(
            decode_button_packet(packet),
            {"seq": 99, "index": 0, "value": 255},
        )

    def test_rejects_invalid_button_and_analog_trigger_indices(self):
        for index in (17, 6, 7):
            self.assertIsNone(
                decode_button_packet(BUTTON_PACKET.pack(VERSION, 1, index, 255))
            )
        self.assertIsNone(decode_button_packet(b"\x02\x00"))

    def test_ack_is_fixed_nine_byte_binary_packet(self):
        packet = encode_ack(0x10203040, 0x50607080)
        self.assertEqual(len(packet), ACK_PACKET.size)
        self.assertEqual(ACK_PACKET.unpack(packet), (VERSION, 0x10203040, 0x50607080))

    def test_sequence_comparison_handles_wraparound(self):
        self.assertTrue(sequence_is_newer(0, 0xFFFFFFFF))
        self.assertTrue(sequence_is_newer(11, 10))
        self.assertFalse(sequence_is_newer(10, 10))
        self.assertFalse(sequence_is_newer(9, 10))
        self.assertTrue(sequence_is_newer(10, None))


if __name__ == "__main__":
    unittest.main()
