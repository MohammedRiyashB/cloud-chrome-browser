"""Contract tests for the public Cloud PC control-plane shell."""
import unittest

from cloudpc.control_plane import app, health, status


class ControlPlaneTests(unittest.TestCase):
    def test_health_is_process_health_not_vm_readiness(self):
        result = health()
        self.assertTrue(result["ok"])
        self.assertEqual(result["service"], "windows-11-cloud-pc")
        self.assertEqual(result["desktop_gateway"], "not_implemented")

    def test_status_does_not_claim_remote_desktop_is_live(self):
        result = status()
        self.assertFalse(result["vm_boot"])
        self.assertFalse(result["desktop_stream"])
        self.assertFalse(result["tv_mouse_input"])
        self.assertFalse(result["phone_keyboard_input"])

    def test_public_routes_exist(self):
        paths = {route.path for route in app.routes}
        self.assertTrue({"/", "/tv", "/phone", "/healthz", "/api/status"}.issubset(paths))


if __name__ == "__main__":
    unittest.main()
