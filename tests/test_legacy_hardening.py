import json
import unittest

from auth_server import LoginRateLimiter
from control_server import build_input_command


class LoginRateLimiterTests(unittest.TestCase):
    def test_blocks_after_configured_failures(self):
        now = [100.0]
        limiter = LoginRateLimiter(limit=3, window=60, clock=lambda: now[0])
        for _ in range(3):
            limiter.record_failure("192.0.2.1")
        self.assertGreater(limiter.retry_after("192.0.2.1"), 0)

    def test_expires_failures_after_window(self):
        now = [100.0]
        limiter = LoginRateLimiter(limit=2, window=30, clock=lambda: now[0])
        limiter.record_failure("192.0.2.2")
        limiter.record_failure("192.0.2.2")
        now[0] = 131.0
        self.assertEqual(limiter.retry_after("192.0.2.2"), 0)

    def test_success_clears_failed_attempts(self):
        limiter = LoginRateLimiter(limit=2, window=60)
        limiter.record_failure("192.0.2.3")
        limiter.clear("192.0.2.3")
        self.assertEqual(limiter.retry_after("192.0.2.3"), 0)


class LegacyControlValidationTests(unittest.TestCase):
    def test_rejects_non_object_json(self):
        self.assertIsNone(build_input_command("[]"))

    def test_clamps_mouse_coordinates(self):
        self.assertEqual(
            build_input_command('{"type":"move","x":9000,"y":-5}'),
            ("xdotool", "mousemove", "4096", "0"),
        )

    def test_rejects_key_command_injection(self):
        self.assertIsNone(build_input_command('{"type":"down","key":"a;whoami"}'))

    def test_rejects_invalid_numeric_values(self):
        self.assertIsNone(
            build_input_command('{"type":"click","button":"not-a-number"}')
        )

    def test_ignores_zero_delta_wheel_event(self):
        self.assertIsNone(build_input_command('{"type":"wheel","delta":0}'))

    def test_text_input_is_bounded_and_strips_control_chars(self):
        command = build_input_command(
            json.dumps({"type": "text", "value": "hello\u0000world"})
        )
        self.assertEqual(command[-1], "helloworld")
        long_command = build_input_command(
            json.dumps({"type": "text", "value": "x" * 200})
        )
        self.assertEqual(len(long_command[-1]), 120)

    def test_rejects_oversized_messages(self):
        oversized = json.dumps({"type": "text", "value": "x" * 20000})
        self.assertIsNone(build_input_command(oversized))


if __name__ == "__main__":
    unittest.main()
