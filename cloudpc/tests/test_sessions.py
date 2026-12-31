import unittest
import time
from cloudpc.security.sessions import SessionRegistry


class SessionTests(unittest.TestCase):
    def test_separate_role_tokens_and_phone_pin_exchange(self):
        registry = SessionRegistry()
        state, tokens, pin = registry.create()
        self.assertEqual(set(tokens), {"host", "tv"})
        self.assertTrue(registry.authenticate(state, "host", tokens["host"]))
        self.assertFalse(registry.authenticate(state, "tv", tokens["host"]))
        self.assertTrue(registry.authenticate(state, "tv", tokens["tv"]))
        self.assertEqual(len(pin), 6)
        self.assertTrue(pin.isdigit())
        self.assertTrue(registry.authenticate_phone_pin(state, pin))
        self.assertFalse(registry.authenticate_phone_pin(state, "12345"))
        phone_token = registry.issue_phone_token(state)
        self.assertTrue(registry.authenticate(state, "phone", phone_token))
        self.assertFalse(registry.authenticate(state, "phone", "wrong"))

    def test_pin_lookup_and_rotation(self):
        registry = SessionRegistry()
        state, _, pin = registry.create()
        self.assertIs(registry.find_by_phone_pin(pin), state)
        fresh_pin = registry.rotate_phone_pin(state)
        self.assertEqual(len(fresh_pin), 6)
        self.assertNotEqual(fresh_pin, pin)
        self.assertIsNone(registry.find_by_phone_pin(pin))
        self.assertIs(registry.find_by_phone_pin(fresh_pin), state)

    def test_active_sessions_have_unique_pairing_pins(self):
        registry = SessionRegistry()
        pins = [registry.create()[2] for _ in range(100)]
        self.assertEqual(len(pins), len(set(pins)))

    def test_tv_login_uses_role_token_and_rotating_pin_revokes_phone_token(self):
        registry = SessionRegistry()
        state, tokens, old_pin = registry.create()
        self.assertIs(registry.find_by_token("tv", tokens["tv"]), state)
        self.assertIsNone(registry.find_by_token("tv", tokens["host"]))
        old_phone_token = registry.issue_phone_token(state)
        self.assertTrue(registry.authenticate(state, "phone", old_phone_token))
        new_pin = registry.rotate_phone_pin(state)
        self.assertNotEqual(new_pin, old_pin)
        self.assertFalse(registry.authenticate(state, "phone", old_phone_token))
        self.assertIsNone(registry.find_by_phone_pin(old_pin))
        self.assertIs(registry.find_by_phone_pin(new_pin), state)

    def test_pairing_pin_expires_separately_and_rotation_refreshes_it(self):
        registry = SessionRegistry()
        state, _, pin = registry.create()
        self.assertTrue(registry.authenticate_phone_pin(state, pin))
        state.phone_pin_expires_at = 0
        self.assertFalse(registry.authenticate_phone_pin(state, pin))
        self.assertIsNone(registry.find_by_phone_pin(pin))
        fresh_pin = registry.rotate_phone_pin(state)
        self.assertTrue(registry.authenticate_phone_pin(state, fresh_pin))
        self.assertGreater(state.phone_pin_expires_at, int(time.time()))

    def test_expired_session_removed(self):
        registry = SessionRegistry()
        state, _, _ = registry.create()
        state.expires_at = 0
        self.assertIsNone(registry.get(state.session_id))
        self.assertNotIn(state.session_id, registry.sessions)

    def test_session_limit(self):
        registry = SessionRegistry()
        for _ in range(registry.MAX_SESSIONS):
            registry.create()
        with self.assertRaises(RuntimeError):
            registry.create()
        next(iter(registry.sessions.values())).expires_at = 0
        registry.create()
        self.assertEqual(len(registry.sessions), registry.MAX_SESSIONS)


if __name__ == "__main__":
    unittest.main()
