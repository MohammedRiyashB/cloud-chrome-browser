import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "firebase" / "public"
BUILDER_PATH = ROOT / "scripts" / "build_firebase_frontend.py"
SPEC = importlib.util.spec_from_file_location("firebase_frontend_builder", BUILDER_PATH)
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


class FirebaseFrontendTests(unittest.TestCase):
    def test_firebase_hosts_only_the_static_frontend_directory(self):
        config = json.loads((ROOT / "firebase.json").read_text(encoding="utf-8"))
        hosting = config["hosting"]
        self.assertEqual(hosting["public"], "firebase/public")
        self.assertTrue(hosting["cleanUrls"])
        self.assertFalse(hosting["trailingSlash"])

    def test_runtime_config_has_no_secret_fields(self):
        config = (PUBLIC / "backend-config.js").read_text(encoding="utf-8")
        self.assertIn("backendUrl", config)
        for secret_name in ("RELAY_SECRET", "BROWSER_PASSWORD", "TURN_CREDENTIAL", "serviceAccount"):
            self.assertNotIn(secret_name, config)

    def test_firebase_pages_route_websockets_to_the_configured_backend(self):
        expectations = {
            "index.html": ('CloudChromeNetwork.websocket("/ws")', "/ws"),
            "controller.html": ('CloudChromeNetwork.websocket("/controller/ws")', "/controller/ws"),
            "gamepad-test.html": ('CloudChromeNetwork.websocket("/gamepad-test/ws")', "/gamepad-test/ws"),
        }
        for filename, (marker, route) in expectations.items():
            page = (PUBLIC / filename).read_text(encoding="utf-8")
            self.assertIn(marker, page, filename)
            self.assertIn('src="/backend.js"', page, filename)
            self.assertNotIn('location.host + "' + route + '"', page, filename)


    def test_build_cli_updates_and_refreshes_only_an_https_backend_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            config_path = pathlib.Path(directory) / "backend-config.js"
            config_path.write_text(
                'window.CLOUD_CHROME_CONFIG = Object.freeze({\\n  backendUrl: ""\\n});\\n',
                encoding="utf-8",
            )
            original_public = BUILDER.PUBLIC
            BUILDER.PUBLIC = pathlib.Path(directory)
            try:
                BUILDER.configure_backend("https://first.example.trycloudflare.com")
                first = config_path.read_text(encoding="utf-8")
                self.assertIn('backendUrl: "https://first.example.trycloudflare.com"', first)
                BUILDER.configure_backend("https://second.example.trycloudflare.com/")
                second = config_path.read_text(encoding="utf-8")
                self.assertIn('backendUrl: "https://second.example.trycloudflare.com"', second)
                self.assertNotIn("first.example", second)
                for invalid in (
                    "http://insecure.example",
                    "https://example.com/path",
                    "https://user:pass@example.com",
                    "https://example.com?token=bad",
                ):
                    with self.assertRaises(ValueError):
                        BUILDER.configure_backend(invalid)
            finally:
                BUILDER.PUBLIC = original_public

    def test_backend_adapter_enforces_https_and_emits_wss(self):
        adapter = (PUBLIC / "backend.js").read_text(encoding="utf-8")
        self.assertIn('parsed.protocol === "https:"', adapter)
        self.assertIn('return "wss://" + target.host', adapter)


if __name__ == "__main__":
    unittest.main()
