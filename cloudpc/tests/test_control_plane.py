import ast
import inspect
import unittest
from cloudpc import control_plane
from cloudpc.control_plane import app,health,status


class ControlPlaneTests(unittest.TestCase):
    def test_health_is_signaling_only(self):
        result=health()
        self.assertTrue(result["ok"])
        self.assertFalse(result["video_relay"])

    def test_status_does_not_claim_live_vm(self):
        result=status()
        self.assertIn("not-live-reported",result["vm_boot"])
        self.assertIn("implemented-not-live",result["desktop_stream"])

    def test_phone_disconnect_helper_is_defined_once(self):
        tree=ast.parse(inspect.getsource(control_plane))
        names=[node.name for node in ast.walk(tree) if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))]
        self.assertEqual(names.count("disconnect_phone_clients"),1)

    def test_routes(self):
        paths={route.path for route in app.routes}
        self.assertTrue({
            "/healthz","/api/status","/api/sessions","/api/ice",
            "/api/sessions/{session_id}/phone-auth","/api/tv-auth","/api/phone-auth",
            "/api/sessions/{session_id}/phone-pin","/ws/{session_id}/{role}",
            "/tv","/phone","/controller"
        }.issubset(paths))


if __name__=="__main__":
    unittest.main()
