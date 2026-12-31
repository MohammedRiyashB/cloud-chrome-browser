import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ColabAutoStartTests(unittest.TestCase):
    def test_agent_prepares_browser_before_reporting_ready(self):
        agent = (ROOT / "kaggle_agent.py").read_text(encoding="utf-8")
        run_session = agent[agent.index("async def run_session"):agent.index("\n\nasync def main():")]
        self.assertIn("if not await nvenc_available():", run_session)
        self.assertIn("await session.start()", run_session)
        self.assertLess(
            run_session.index("await session.start()"),
            run_session.index("await send_json(ws, readiness)"),
        )
        for field in ('"browser_started"', '"audio_ready"', '"nvenc_ready"', '"gamepad_backend"'):
            self.assertIn(field, run_session)

    def test_colab_relay_health_exposes_notebook_runtime_state(self):
        relay = (ROOT / "relay_server.py").read_text(encoding="utf-8")
        for field in (
            '"agent_ready"', '"browser_started"', '"audio_ready"',
            '"nvenc_ready"', '"gamepad_backend"', '"controller_connected"',
        ):
            self.assertIn(field, relay)
        self.assertIn('agent_runtime.update({', relay)
        self.assertIn('if kind == "agent-ready":', relay)

    def test_colab_bootstrap_installs_audio_and_webrtc_then_runs_agent(self):
        bootstrap = (ROOT / "colab_bootstrap.py").read_text(encoding="utf-8")
        for marker in (
            '"pulseaudio"', '"pulseaudio-utils"', '"pactl"',
            '"requirements-webrtc.txt"', '"playwright", "install", "chromium"',
            '"kaggle_agent.py"', '"ENABLE_AUDIO", "1"',
            '"CAPTURE_MODE", "x11grab"',
        ):
            self.assertIn(marker, bootstrap)


if __name__ == "__main__":
    unittest.main()
